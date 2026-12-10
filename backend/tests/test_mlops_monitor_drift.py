"""Testes determinísticos do monitor MLOps, detecção de drift e avaliação shadow (#131)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.experiments.mlops_monitor_drift import (
    DEFAULT_DEEPSEEK_PATH,
    DEFAULT_OLLAMA_PATH,
    RegraAlvoAusente,
    agregar_logs_estruturados,
    avaliar_alertas_mlops,
    avaliar_shadow,
    executar_ensaio_drift_e_recuperacao,
    resumir_avaliacao_referencia,
)


def _carregar_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_resumo_e_alertas_referencia_deepseek_ok():
    payload = _carregar_json(DEFAULT_DEEPSEEK_PATH)
    metricas = resumir_avaliacao_referencia(payload)

    assert metricas["total_perguntas"] == 15
    assert metricas["status_200_qtd"] == 14
    # Hit@3 estrito: só as 5 perguntas com item nomeado no gabarito.
    assert metricas["hit3_qtd"] == 5
    assert metricas["hit3_denominador"] == 5
    assert metricas["hit3_pct"] == 100.0
    # Aderência de fonte: 6 perguntas por categoria, informativa.
    assert metricas["aderencia_fonte_denominador"] == 6
    assert metricas["aderencia_fonte_pct"] == 100.0
    assert metricas["cobertura_links_pct"] == 100.0
    assert metricas["taxa_erro_http_pct"] == 6.7
    assert metricas["chat_mediana_s"] == 5.557
    assert metricas["chat_p95_nearest_rank_s"] == 6.575
    # A #81 não gravou event_ranking: fallback "não medido", nunca 0%.
    assert metricas["fallback_medido"] is False
    assert metricas["taxa_fallback_pct"] is None
    # Bases consistentes: 5/14 respostas 200 em até 5 s; 6/15 contando o 502 rápido (igual à #81).
    assert (metricas["ate_5s_200_qtd"], metricas["ate_5s_200_pct"]) == (5, 35.7)
    assert (metricas["ate_5s_todas_qtd"], metricas["ate_5s_todas_pct"]) == (6, 40.0)
    assert metricas["ate_5s_todas_qtd"] == payload["resumo"]["ate_5s_qtd"]

    alertas = avaliar_alertas_mlops(metricas)
    assert alertas["status_geral"] == "OK"
    assert alertas["total_alertas"] == 0
    assert [a["codigo"] for a in alertas["avisos_informativos"]] == ["METRICA_NAO_MEDIDA"]


def test_ensaio_drift_induzido_dispara_alertas_e_revalida_recuperacao():
    payload = _carregar_json(DEFAULT_DEEPSEEK_PATH)
    ensaio = executar_ensaio_drift_e_recuperacao(payload)

    # Referência saudável
    assert ensaio["referencia"]["avaliacao_alertas"]["status_geral"] == "OK"

    # Cenário A: drift de recuperação (Hit@3 < 90%) e queda de cobertura de fontes (< 85%)
    cen_a = ensaio["cenario_a_drift_dados_recuperacao"]
    codigos_a = {a["codigo"] for a in cen_a["avaliacao_alertas"]["alertas"]}
    assert cen_a["avaliacao_alertas"]["status_geral"] == "CRITICAL"
    assert "DRIFT_RECUPERACAO_HIT3" in codigos_a
    assert "QUEDA_COBERTURA_FONTES" in codigos_a
    assert cen_a["metricas"]["hit3_pct"] < 90.0

    # Cenário B: degradação de provedor (erros > 10%) e fallback alto (> 15%)
    cen_b = ensaio["cenario_b_degradacao_provedor_fallback"]
    codigos_b = {a["codigo"] for a in cen_b["avaliacao_alertas"]["alertas"]}
    assert cen_b["avaliacao_alertas"]["status_geral"] == "CRITICAL"
    assert "DEGRADACAO_PROVEDOR_ERROS" in codigos_b
    assert "FALLBACK_OPERACIONAL_ALTO" in codigos_b

    # Revalidação pós-recuperação retorna ao estado OK
    reval = ensaio["revalidacao_pos_recuperacao"]
    assert reval["recuperado_com_sucesso"] is True
    assert reval["avaliacao_alertas"]["status_geral"] == "OK"


def test_avaliacao_shadow_promove_deepseek_e_rejeita_candidata_degradada():
    m_ollama = resumir_avaliacao_referencia(_carregar_json(DEFAULT_OLLAMA_PATH))
    m_deepseek = resumir_avaliacao_referencia(_carregar_json(DEFAULT_DEEPSEEK_PATH))

    shadow_ok = avaliar_shadow(m_ollama, m_deepseek)
    assert shadow_ok["decisao"] == "PROMOVER"
    assert shadow_ok["interferencia_usuario"] is False
    assert shadow_ok["deltas"]["delta_mediana_s"] < 0
    assert shadow_ok["deltas"]["delta_p95_s"] < 0

    # Se a candidata degradar Hit@3 ou erro HTTP, decisão deve ser rollback
    candidata_ruim = dict(m_deepseek, hit3_pct=72.7, taxa_erro_http_pct=20.0)
    shadow_rollback = avaliar_shadow(m_ollama, candidata_ruim)
    assert shadow_rollback["decisao"] == "MANTER_BASELINE_ROLLBACK"
    assert shadow_rollback["criterios_promocao"]["hit3_acima_do_limiar"] is False
    assert shadow_rollback["criterios_promocao"]["taxa_erro_dentro_do_limiar"] is False


def test_agregacao_logs_estruturados_descarta_pii_e_calcula_metricas():
    logs = [
        {
            "event": "chat_response",
            "provider": "deepseek",
            "model": "deepseek-flash",
            "status_code": 200,
            "total_elapsed_ms": 4200.0,
            "pergunta_usuario": "Texto sensivel com endereco Rua X",
            "api_key": "segredo-nao-deve-aparecer",
        },
        {
            "event": "chat_response",
            "provider": "deepseek",
            "model": "deepseek-flash",
            "status_code": 502,
            "total_elapsed_ms": 1950.0,
            "event_ranking": "text_fallback",
        },
        {
            "event": "planner_fase",
            "fase": "planejar",
            "status_code": 200,
            "duracao_ms": 5100.0,
        },
        {
            "event": "planner_catalogo",
            "origem": "parcial",
        },
    ]

    resumo = agregar_logs_estruturados(logs)
    serializado = json.dumps(resumo)
    assert "Texto sensivel" not in serializado
    assert "segredo-nao-deve-aparecer" not in serializado

    ds = resumo["chat_response_por_modelo"]["deepseek/deepseek-flash"]
    assert ds["total"] == 2
    assert ds["erros"] == 1
    assert ds["taxa_erro_pct"] == 50.0
    assert ds["taxa_fallback_pct"] == 50.0
    assert resumo["planner_fase"]["planejar"]["total"] == 1
    assert resumo["planner_catalogo"]["taxa_degradacao_pct"] == 100.0


def test_agregacao_separa_respostas_sem_modelo_e_le_fallback_do_log_real():
    """#131: model=None vira 'sem_modelo' (nunca 'None') e event_ranking do log conta fallback."""
    logs = [
        {"event": "chat_response", "provider": "deepseek", "model": "deepseek-flash",
         "status_code": 200, "total_elapsed_ms": 5000.0, "event_ranking": "hybrid"},
        {"event": "chat_response", "provider": "deepseek", "model": None,
         "status_code": 200, "total_elapsed_ms": 40.0, "event_ranking": None},
        {"event": "chat_response", "provider": "deepseek", "model": None,
         "status_code": 200, "total_elapsed_ms": 60.0, "event_ranking": "text_fallback"},
    ]

    resumo = agregar_logs_estruturados(logs)["chat_response_por_modelo"]
    assert set(resumo) == {"deepseek/deepseek-flash", "deepseek/sem_modelo"}
    assert not any(chave.endswith("/None") for chave in resumo)
    assert resumo["deepseek/deepseek-flash"]["mediana_ms"] == 5000.0
    assert resumo["deepseek/sem_modelo"]["total"] == 2
    assert resumo["deepseek/sem_modelo"]["taxa_fallback_pct"] == 50.0


def test_pergunta_com_alvo_sem_regra_falha_em_vez_de_contar_acerto():
    payload = _carregar_json(DEFAULT_DEEPSEEK_PATH)
    payload["resultados"].append(
        {"id": "NOVA-01", "espera_alvo": True, "chat_status": 200, "chat_s": 1.0,
         "top3_codigos": ["PSS-002"], "links_na_resposta": []}
    )
    with pytest.raises(RegraAlvoAusente, match="NOVA-01"):
        resumir_avaliacao_referencia(payload)


def test_aderencia_de_fonte_nao_conta_como_hit3():
    payload = _carregar_json(DEFAULT_DEEPSEEK_PATH)
    for item in payload["resultados"]:
        if item["id"] == "EV-01":  # pergunta por categoria: só a fonte é verificável
            item["top3_codigos"] = ["PSS-001", "PSS-002", "PSS-003"]
    metricas = resumir_avaliacao_referencia(payload)
    assert metricas["hit3_pct"] == 100.0  # Hit@3 estrito não muda
    assert metricas["aderencia_fonte_qtd"] == 5  # só a aderência cai
    assert avaliar_alertas_mlops(metricas)["status_geral"] == "OK"


def test_amostra_hit3_insuficiente_gera_aviso():
    payload = _carregar_json(DEFAULT_DEEPSEEK_PATH)
    payload["resultados"] = [r for r in payload["resultados"] if r["id"] != "S3-01"]
    alertas = avaliar_alertas_mlops(resumir_avaliacao_referencia(payload))
    assert "AMOSTRA_INSUFICIENTE_HIT3" in {a["codigo"] for a in alertas["alertas"]}
