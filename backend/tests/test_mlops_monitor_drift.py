"""Testes determinísticos do monitor MLOps, detecção de drift e avaliação shadow (#131)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.experiments.mlops_monitor_drift import (
    DEFAULT_DEEPSEEK_PATH,
    DEFAULT_OLLAMA_PATH,
    RegraAlvoAusente,
    ShadowIncomparavel,
    agregar_logs_estruturados,
    coletar_bateria,
    definir_estrategia_rollback,
    perguntas_da_referencia,
    avaliar_alertas_mlops,
    avaliar_shadow,
    main,
    motivos_de_falha,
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

    # Sem medição nova, a revalidação fica PENDENTE (nunca OK reaproveitando a referência)
    reval = ensaio["revalidacao_pos_recuperacao"]
    assert reval["status"] == "PENDENTE"
    assert reval["recuperado_com_sucesso"] is None


def test_avaliacao_shadow_promove_deepseek_e_rejeita_candidata_degradada():
    m_ollama = resumir_avaliacao_referencia(_carregar_json(DEFAULT_OLLAMA_PATH))
    m_deepseek = resumir_avaliacao_referencia(_carregar_json(DEFAULT_DEEPSEEK_PATH))

    shadow_ok = avaliar_shadow(m_ollama, m_deepseek)
    assert shadow_ok["decisao"] == "PROMOVER"
    assert shadow_ok["interferencia_usuario"] is False
    assert shadow_ok["deltas"]["delta_mediana_s"] < 0
    assert shadow_ok["deltas"]["delta_p95_s"] < 0

    # Candidata degradada contra baseline REPROVADA (qwen): não há para onde voltar
    candidata_ruim = dict(m_deepseek, hit3_pct=80.0, taxa_erro_http_pct=20.0)
    shadow_sem_rollback = avaliar_shadow(m_ollama, candidata_ruim)
    assert shadow_sem_rollback["baseline_aprovada_pela_politica"] is False
    assert shadow_sem_rollback["decisao"] == "REJEITAR_CANDIDATA_SEM_ROLLBACK_APROVADO"
    assert shadow_sem_rollback["criterios_promocao"]["hit3_acima_do_limiar"] is False
    assert shadow_sem_rollback["criterios_promocao"]["taxa_erro_dentro_do_limiar"] is False

    # Candidata degradada contra baseline APROVADA (deepseek): rollback para a baseline
    shadow_rollback = avaliar_shadow(m_deepseek, candidata_ruim)
    assert shadow_rollback["decisao"] == "MANTER_BASELINE_ROLLBACK"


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


def _execucao_nova(executado_em: str) -> dict:
    payload = _carregar_json(DEFAULT_DEEPSEEK_PATH)
    payload["resumo"] = {**payload["resumo"], "executado_em": executado_em, "git_sha": "abc1234"}
    for item in payload["resultados"]:
        item["event_ranking"] = "hybrid"
    return payload


def test_revalidacao_com_execucao_nova_posterior_ao_incidente():
    ensaio = executar_ensaio_drift_e_recuperacao(
        _carregar_json(DEFAULT_DEEPSEEK_PATH), _execucao_nova("2026-12-11T10:00:00+00:00")
    )
    reval = ensaio["revalidacao_pos_recuperacao"]
    assert reval["status"] == "OK"
    assert reval["recuperado_com_sucesso"] is True
    assert reval["git_sha"] == "abc1234"
    assert reval["metricas"]["taxa_fallback_pct"] == 0.0  # agora medido


def test_revalidacao_anterior_ao_incidente_e_rejeitada():
    # A referência da #81 é de 2026-12-08T14:53:07 (hora de Brasília); uma execução antes disso não vale.
    ensaio = executar_ensaio_drift_e_recuperacao(
        _carregar_json(DEFAULT_DEEPSEEK_PATH), _execucao_nova("2026-12-08T17:00:00+00:00")
    )
    reval = ensaio["revalidacao_pos_recuperacao"]
    assert reval["status"] == "INVALIDA"
    assert reval["recuperado_com_sucesso"] is None
    # Reaproveitar a própria referência também não vale (mesmo instante).
    ref = _carregar_json(DEFAULT_DEEPSEEK_PATH)
    assert executar_ensaio_drift_e_recuperacao(ref, ref)["revalidacao_pos_recuperacao"]["status"] == "INVALIDA"


def test_rollback_nunca_aponta_para_configuracao_reprovada():
    m_ollama = resumir_avaliacao_referencia(_carregar_json(DEFAULT_OLLAMA_PATH))
    m_deepseek = resumir_avaliacao_referencia(_carregar_json(DEFAULT_DEEPSEEK_PATH))
    estrategia = definir_estrategia_rollback({"ollama_qwen": m_ollama, "deepseek_flash": m_deepseek})

    assert estrategia["alvo_rollback"]["model"] == "deepseek-flash"
    assert estrategia["alvo_rollback"]["git_sha"] == "c97346e"
    assert "revisão aprovada (c97346e)" in estrategia["mecanismo"]
    assert "pre_requisito" in estrategia
    contingencia, = estrategia["contingencia_degradada"]
    assert contingencia["model"] == "qwen2.5:3b"
    assert contingencia["status_politica"] == "CRITICAL"

    # Sem nenhuma configuração aprovada, não há alvo e o mecanismo manda escalar.
    so_reprovada = definir_estrategia_rollback({"ollama_qwen": m_ollama})
    assert so_reprovada["alvo_rollback"] is None
    assert "Nenhuma configuração aprovada" in so_reprovada["mecanismo"]

    texto = avaliar_shadow(m_ollama, m_deepseek, estrategia_rollback=estrategia)["criterio_rollback"]
    assert "c97346e" in texto and "qwen" not in texto


class _RespostaFalsa:
    def __init__(self, status: int, corpo: dict):
        self.status, self._corpo = status, json.dumps(corpo).encode("utf-8")

    def read(self):
        return self._corpo

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_coletor_grava_formato_81_com_event_ranking_sem_texto_da_resposta():
    from urllib.error import HTTPError

    chamadas = []

    def abrir(req, timeout):
        corpo = json.loads(req.data) if req.data else None
        chamadas.append((req.get_method(), req.full_url, corpo))
        if req.full_url.endswith("/api/health"):
            return _RespostaFalsa(200, {"status": "configured", "provider": "deepseek", "model": "deepseek-flash",
                                        "catalog_source": "supabase",
                                        "catalog_tables": ["passeios", "eventos_brasilia"]})
        if req.full_url.endswith("/api/retrieve"):
            return _RespostaFalsa(200, {
                "event_ranking": "text_fallback" if "Catedral" in corpo["message"] else "hybrid",
                "matches": [{"codigo": "PSS-002", "catalog_table": "passeios"},
                            {"codigo": "EVT-x", "catalog_table": "eventos_brasilia"}],
            })
        if "Museu" in corpo["message"]:
            raise HTTPError(req.full_url, 502, "Bad Gateway", {}, None)
        return _RespostaFalsa(200, {
            "message": "Resposta SECRETA com fonte https://exemplo.org/catedral.",
            "place_references": [{"codigo": "PSS-002", "fonte_url": "https://exemplo.org/pss-002"}],
        })

    perguntas = perguntas_da_referencia(_carregar_json(DEFAULT_DEEPSEEK_PATH))[:2]
    dormidas = []
    coleta = coletar_bateria("https://homolog.exemplo/", perguntas, git_sha_alvo="abc1234",
                             intervalo_s=3.0, abrir=abrir, dormir=dormidas.append)

    assert dormidas == [3.0]  # espaça as chamadas de IA (limite por minuto)
    assert [c[1] for c in chamadas] == [
        "https://homolog.exemplo/api/health",
        "https://homolog.exemplo/api/retrieve", "https://homolog.exemplo/api/chat",
        "https://homolog.exemplo/api/retrieve", "https://homolog.exemplo/api/chat",
    ]
    assert chamadas[2][2]["catalog_source"] == "supabase"
    assert chamadas[2][2]["catalog_tables"] == ["passeios", "eventos_brasilia"]  # as tabelas da própria API

    s3_01, s3_02 = coleta["resultados"]
    assert s3_01["top3_codigos"] == ["PSS-002", "EVT-x"]
    assert s3_01["event_ranking"] == "text_fallback"
    assert s3_01["links_na_resposta"] == ["https://exemplo.org/catedral", "https://exemplo.org/pss-002"]
    assert s3_02["chat_status"] == 502 and s3_02["links_na_resposta"] == []
    assert coleta["resumo"]["git_sha"] == "abc1234"
    assert coleta["resumo"]["status_200_qtd"] == 1
    assert "SECRETA" not in json.dumps(coleta)  # texto da resposta não é gravado

    # O formato é aceito pelo monitor e o fallback passa a ser medido.
    metricas = resumir_avaliacao_referencia(coleta)
    assert metricas["fallback_medido"] is True
    assert metricas["taxa_fallback_pct"] == 50.0


def test_comparativo_entre_revisoes_diferentes_e_replay_nao_shadow():
    m_ollama = resumir_avaliacao_referencia(_carregar_json(DEFAULT_OLLAMA_PATH))
    m_deepseek = resumir_avaliacao_referencia(_carregar_json(DEFAULT_DEEPSEEK_PATH))
    res = avaliar_shadow(m_ollama, m_deepseek)
    assert res["modo"] == "comparativo_offline_replay"
    assert res["mesma_revisao"] is False
    assert res["mesmas_consultas"] is True
    assert res["trafego_real"] is False
    assert res["execucoes"]["baseline"]["git_sha"] == "d48b76c"
    assert res["execucoes"]["candidata"]["git_sha"] == "c97346e"
    assert "Não é shadow" in res["aviso_comparabilidade"]

    with pytest.raises(ShadowIncomparavel, match="d48b76c"):
        avaliar_shadow(m_ollama, m_deepseek, exigir_mesma_revisao=True)


def test_shadow_mesma_revisao_aceita_so_mesmo_sha_e_mesmas_consultas():
    base = _execucao_nova("2026-12-11T10:00:00+00:00")
    cand = _execucao_nova("2026-12-11T10:30:00+00:00")
    m_base, m_cand = resumir_avaliacao_referencia(base), resumir_avaliacao_referencia(cand)
    res = avaliar_shadow(m_base, m_cand, exigir_mesma_revisao=True)
    assert res["modo"] == "shadow_mesma_revisao"
    assert res["decisao"] == "PROMOVER"

    cand["resultados"] = cand["resultados"][:-1]  # uma consulta a menos
    with pytest.raises(ShadowIncomparavel, match="mesmas consultas = False"):
        avaliar_shadow(m_base, resumir_avaliacao_referencia(cand), exigir_mesma_revisao=True)

    sem_sha = dict(m_base, git_sha="desconhecido")
    with pytest.raises(ShadowIncomparavel):
        avaliar_shadow(sem_sha, dict(m_cand, git_sha="desconhecido"), exigir_mesma_revisao=True)


def test_simulacao_de_drift_nunca_falha_o_ci(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    saida = tmp_path / "relatorio.json"
    assert main(["--output", str(saida), "--falhar-em-alerta"]) == 0
    relatorio = json.loads(saida.read_text(encoding="utf-8"))
    assert relatorio["ensaio_drift_e_recuperacao"]["cenario_a_drift_dados_recuperacao"][
        "avaliacao_alertas"]["status_geral"] == "CRITICAL"
    assert relatorio["sinais_reais_de_falha"] == []


def test_coleta_atual_critica_falha_o_ci_e_escreve_resumo(tmp_path, monkeypatch):
    coleta = _execucao_nova("2026-12-11T10:00:00+00:00")
    for item in coleta["resultados"][:4]:
        item["chat_status"] = 502
    arquivo = tmp_path / "coleta.json"
    arquivo.write_text(json.dumps(coleta), encoding="utf-8")
    resumo = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(resumo))

    args = ["--output", str(tmp_path / "r.json"), "--coleta-atual-json", str(arquivo)]
    assert main(args) == 0  # sem a opção, só informa
    assert main([*args, "--falhar-em-alerta"]) == 1
    texto = resumo.read_text(encoding="utf-8")
    assert "COLETA_ATUAL_DEGRADACAO_PROVEDOR_ERROS" in texto
    assert "nunca falham o workflow" in texto


def test_motivos_de_falha_sonda_e_revalidacao():
    assert motivos_de_falha({"sonda_producao_azure": {"health_ok": True, "retrieve_probe_ok": False}}) == [
        "SONDA_RETRIEVE_FALHOU"
    ]
    pendente = {"ensaio_drift_e_recuperacao": {"revalidacao_pos_recuperacao": {"status": "PENDENTE"}}}
    assert motivos_de_falha(pendente) == []
    invalida = {"ensaio_drift_e_recuperacao": {"revalidacao_pos_recuperacao": {"status": "INVALIDA"}}}
    assert motivos_de_falha(invalida) == ["REVALIDACAO_INVALIDA"]


def test_coletor_aborta_se_health_falhar_e_registra_a_causa():
    import ssl
    from urllib.error import URLError

    from backend.experiments.mlops_monitor_drift import AmbienteIndisponivel

    def abrir(req, timeout):
        raise URLError(ssl.SSLCertVerificationError("certificate verify failed"))

    perguntas = perguntas_da_referencia(_carregar_json(DEFAULT_DEEPSEEK_PATH))
    with pytest.raises(AmbienteIndisponivel, match="URLError:SSLCertVerificationError"):
        coletar_bateria("https://x.exemplo", perguntas, git_sha_alvo="abc1234", abrir=abrir, dormir=lambda s: None)


def test_coletor_aborta_se_o_chat_recusar_o_contrato():
    from urllib.error import HTTPError

    from backend.experiments.mlops_monitor_drift import AmbienteIndisponivel

    def abrir(req, timeout):
        if req.full_url.endswith("/api/health"):
            return _RespostaFalsa(200, {"status": "configured", "catalog_source": "supabase"})
        if req.full_url.endswith("/api/retrieve"):
            return _RespostaFalsa(200, {"matches": []})
        raise HTTPError(req.full_url, 409, "Conflict", {}, None)

    perguntas = perguntas_da_referencia(_carregar_json(DEFAULT_DEEPSEEK_PATH))
    with pytest.raises(AmbienteIndisponivel, match="S3-01 com 409"):
        coletar_bateria("https://x.exemplo", perguntas, git_sha_alvo="abc1234", abrir=abrir, dormir=lambda s: None)


def test_agregacao_sem_event_ranking_nao_mede_fallback():
    logs = [{"event": "chat_response", "provider": "deepseek", "model": "deepseek-flash",
             "status_code": 200, "total_elapsed_ms": 1000.0}]
    assert agregar_logs_estruturados(logs)["chat_response_por_modelo"][
        "deepseek/deepseek-flash"]["taxa_fallback_pct"] is None


def test_bateria_ampliada_tem_11_alvos_nomeados_e_regras_para_todos():
    from backend.experiments.mlops_monitor_drift import (
        DEFAULT_BATERIA_PATH, REGRAS_HIT3_ESTRITO, carregar_bateria, classificar_alvo,
    )

    perguntas = carregar_bateria(DEFAULT_BATERIA_PATH)
    assert len(perguntas) == 21
    ids_81 = [r["id"] for r in _carregar_json(DEFAULT_DEEPSEEK_PATH)["resultados"]]
    assert [p["id"] for p in perguntas[:15]] == ids_81  # a bateria da #81 fica intacta
    estritos = [p["id"] for p in perguntas if classificar_alvo(p) == "estrito"]
    assert len(estritos) == 11
    assert set(estritos) == set(REGRAS_HIT3_ESTRITO)


def test_item_parecido_nao_conta_como_acerto_no_alvo_nomeado():
    from backend.experiments.mlops_monitor_drift import verificar_hit3

    item = {"id": "NM-01", "espera_alvo": True, "top3_codigos": ["PSS-035", "EVT-x", "PSS-002"]}
    assert verificar_hit3(item) is False  # Torre de TV Digital não é a Torre de TV
    item["top3_codigos"] = ["PSS-035", "PSS-001"]
    assert verificar_hit3(item) is True


def test_bateria_com_alvo_sem_regra_falha_antes_da_rede(tmp_path):
    from backend.experiments.mlops_monitor_drift import carregar_bateria

    arquivo = tmp_path / "b.json"
    arquivo.write_text(json.dumps({"perguntas": [
        {"id": "XX-01", "espera_alvo": True, "pergunta": "?"}]}), encoding="utf-8")
    with pytest.raises(RegraAlvoAusente, match="XX-01"):
        carregar_bateria(arquivo)
