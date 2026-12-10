"""Monitoramento MLOps, detecção de drift, avaliação shadow e ensaio de recuperação.

Issue #131 — [MLOps] Validar monitoramento, detecção de drift e resposta à degradação.

Reaproveita:
- Eventos estruturados ``chat_response``, ``planner_fase`` e ``planner_catalogo``
  (logger ``uvicorn.error`` em JSON, sem texto de usuário, endereços ou credenciais);
- Evidências de referência da #81 (15 consultas padronizadas em Ollama ``qwen2.5:3b``
  e DeepSeek ``deepseek-flash``);
- Sonda somente leitura opcional em produção (Azure Container Apps ``/api/health`` e
  ``/api/retrieve`` com consulta sintética).

Uso:
    .venv/bin/python -m backend.experiments.mlops_monitor_drift
    .venv/bin/python -m backend.experiments.mlops_monitor_drift \\
        --azure-url https://bsbora-demo.wittytree-5ccf34a7.northcentralus.azurecontainerapps.io

    # Coleta uma execução nova da bateria da #81 (gera JSON no mesmo formato, com event_ranking):
    .venv/bin/python -m backend.experiments.mlops_monitor_drift \\
        --coletar <URL> --revisao <SHA implantado> --saida-coleta <arquivo.json>

    # Usa essa execução como revalidação pós-recuperação (sem ela, a revalidação fica PENDENTE):
    .venv/bin/python -m backend.experiments.mlops_monitor_drift \\
        --revalidacao-json <arquivo.json> [--incidente-em 2026-12-10T12:00:00+00:00]
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import os
import re
import statistics
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_OLLAMA_PATH = (
    ROOT_DIR / "documentos" / "semana-7" / "evidencia_avaliacao_chat_rag.json"
)
DEFAULT_DEEPSEEK_PATH = (
    ROOT_DIR / "documentos" / "semana-7" / "evidencia_avaliacao_chat_rag_deepseek.json"
)
DEFAULT_OUTPUT_PATH = (
    ROOT_DIR
    / "documentos"
    / "semana-7"
    / "evidencias"
    / "issue-131"
    / "execucao_mlops_drift.json"
)

# Hit@3 estrito: só perguntas cujo gabarito da #81 nomeia um item do catálogo. O código
# (ou o prefixo do local, no caso do CCBB) precisa constar no top-3. É o indicador que dispara alerta.
REGRAS_HIT3_ESTRITO: dict[str, tuple[str, ...]] = {
    "S3-01": ("PSS-002",),  # Catedral Metropolitana
    "S3-02": ("PSS-011",),  # Museu Nacional da República
    "S3-04": ("PSS-008",),  # Jardim Botânico de Brasília
    "S3-05": ("PSS-007",),  # Parque da Cidade
    "EV-02": ("EVT-CCB-",),  # Eventos do CCBB Brasília
    # Bateria ampliada da #131 (bateria_mlops_131.json). Código exato: um item parecido
    # (Torre de TV Digital PSS-035, Ermida Dom Bosco PSS-023) não conta como acerto.
    "NM-01": ("PSS-001",),  # Torre de TV de Brasília
    "NM-02": ("PSS-003",),  # Congresso Nacional
    "NM-03": ("PSS-005",),  # Palácio do Itamaraty
    "NM-04": ("PSS-010",),  # Memorial JK
    "NM-05": ("PSS-018",),  # Santuário Dom Bosco
    "NM-06": ("PSS-046",),  # Palácio da Alvorada
}

# Aderência de fonte (informativa): perguntas por categoria ("gratuitos", "até R$ 50",
# "Plano Piloto"). O JSON da #81 não traz preço nem região do item recuperado, então só é
# possível verificar se a fonte esperada (passeio, evento ou cinema) apareceu no top-3.
# Isso NÃO comprova relevância e não dispara alerta.
REGRAS_ADERENCIA_FONTE: dict[str, tuple[str, ...]] = {
    "S3-03": ("PSS-",),
    "EV-01": ("EVT-",),
    "EV-03": ("EVT-",),
    "EV-04": ("EVT-",),
    "CN-01": ("CIN-",),
    "CN-02": ("CIN-",),
}

# Abaixo deste número de perguntas com alvo nomeado, o Hit@3 estrito não é conclusivo.
# É o tamanho do conjunto da #81 (5), para as referências gravadas continuarem válidas;
# a bateria de monitoramento da #131 tem 11.
AMOSTRA_MINIMA_HIT3_ESTRITO = 5
DEFAULT_BATERIA_PATH = Path(__file__).resolve().parent / "bateria_mlops_131.json"

POLITICA_MONITORAMENTO_MLOPS: dict[str, Any] = {
    "versao_politica": "1.0.0",
    "janela_avaliacao": "rodada_semanal_ou_pos_release (janela móvel de 7 dias)",
    "amostra_minima_consultas": 15,
    "amostra_minima_alvos_hit3_estrito": AMOSTRA_MINIMA_HIT3_ESTRITO,
    "sensibilidade_hit3_estrito": (
        "Na referência da #81 (5 alvos nomeados), um único erro leva o Hit@3 a 80% e dispara "
        "CRITICAL. Na bateria de monitoramento da #131 (11 alvos), um erro dá 90,9% (OK) e "
        "dois erros dão 81,8% (CRITICAL)."
    ),
    "referencia_baseline": {
        "modelo_producao_anterior": "ollama/qwen2.5:3b",
        "modelo_producao_atual": "deepseek/deepseek-flash",
        "modelo_embeddings": "ollama/embeddinggemma:300m (768d)",
        "hit3_referencia_pct": 100.0,
        "cobertura_links_referencia_pct": 100.0,
        "taxa_erro_http_referencia_pct": 6.7,
        "latencia_mediana_chat_referencia_s": 5.557,
        "latencia_p95_chat_referencia_s": 6.575,
    },
    "limiares": {
        "hit3_min_pct": 90.0,
        "cobertura_links_min_pct": 85.0,
        "cobertura_links_critico_pct": 70.0,
        "taxa_erro_http_max_pct": 10.0,
        "taxa_fallback_max_pct": 15.0,
        "latencia_mediana_chat_alerta_s": 7.0,
        "latencia_mediana_chat_critico_s": 10.0,
        "latencia_p95_chat_alerta_s": 10.0,
        "latencia_p95_chat_critico_s": 15.0,
    },
    "destino_alertas": [
        "Logs estruturados JSON em stdout (uvicorn.error -> Azure Container Apps Log Stream)",
        "Resumo de execução em $GITHUB_STEP_SUMMARY (GitHub Actions)",
        "Artefato versionado em documentos/semana-7/evidencias/issue-131/execucao_mlops_drift.json",
    ],
    "privacidade": (
        "Somente métricas agregadas, códigos de catálogo, revisão Git e tipos de erro; "
        "nunca registra texto livre de usuários, endereços pessoais ou credenciais."
    ),
}

# Campos permitidos ao agregar logs reais de chat_response / planner_fase (bloqueia PII).
_CAMPOS_PERMITIDOS_LOG = frozenset(
    {
        "event",
        "request_id",
        "execution_id",
        "provider",
        "model",
        "status_code",
        "total_elapsed_ms",
        "model_elapsed_ms",
        "model_called",
        "duracao_ms",
        "fase",
        "origem",
        "situacao",
        "erro_tipo",
        "event_ranking",
    }
)


def _percentil_nearest_rank(valores: list[float], p: float) -> float:
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    indice = max(0, min(len(ordenados) - 1, math.ceil((p / 100.0) * len(ordenados)) - 1))
    return round(ordenados[indice], 3)


class RegraAlvoAusente(ValueError):
    """Pergunta com alvo esperado sem regra cadastrada: nunca conta como acerto."""


def _top3_contem(item: dict[str, Any], prefixos: tuple[str, ...]) -> bool:
    codigos = [str(c) for c in (item.get("top3_codigos") or [])[:3]]
    return any(codigo.startswith(prefixo) for codigo in codigos for prefixo in prefixos)


def classificar_alvo(item: dict[str, Any]) -> str | None:
    """Retorna 'estrito', 'aderencia_fonte' ou None (abstenção). Falha se o alvo não tiver regra."""
    if not item.get("espera_alvo"):
        return None
    pergunta_id = str(item.get("id", ""))
    if pergunta_id in REGRAS_HIT3_ESTRITO:
        return "estrito"
    if pergunta_id in REGRAS_ADERENCIA_FONTE:
        return "aderencia_fonte"
    raise RegraAlvoAusente(
        f"Pergunta {pergunta_id!r} espera alvo, mas não tem regra em REGRAS_HIT3_ESTRITO "
        "nem em REGRAS_ADERENCIA_FONTE. Cadastre a regra antes de medir."
    )


def verificar_hit3(item: dict[str, Any]) -> bool:
    """Hit@3 estrito: o código nomeado no gabarito consta no top-3 recuperado."""
    if classificar_alvo(item) != "estrito":
        return False
    return _top3_contem(item, REGRAS_HIT3_ESTRITO[str(item["id"])])


def verificar_aderencia_fonte(item: dict[str, Any]) -> bool:
    """Aderência de fonte (informativa): a fonte esperada aparece no top-3."""
    if classificar_alvo(item) != "aderencia_fonte":
        return False
    return _top3_contem(item, REGRAS_ADERENCIA_FONTE[str(item["id"])])


def resumir_avaliacao_referencia(payload: dict[str, Any]) -> dict[str, Any]:
    """Calcula métricas padronizadas de qualidade, erro, fallback e latência a partir do JSON da #81."""
    resumo_orig = payload.get("resumo") or {}
    health = resumo_orig.get("health") or {}
    resultados = list(payload.get("resultados") or [])

    total = len(resultados)
    sucessos_200 = [r for r in resultados if r.get("chat_status") == 200]
    erros_http = [r for r in resultados if r.get("chat_status") != 200]

    alvos = [r for r in resultados if r.get("espera_alvo")]
    classes = {id(r): classificar_alvo(r) for r in alvos}  # falha se faltar regra
    alvos_estritos = [r for r in alvos if classes[id(r)] == "estrito"]
    alvos_fonte = [r for r in alvos if classes[id(r)] == "aderencia_fonte"]
    hits = [r for r in alvos_estritos if verificar_hit3(r)]
    aderentes = [r for r in alvos_fonte if verificar_aderencia_fonte(r)]

    alvos_200 = [r for r in alvos if r.get("chat_status") == 200]
    com_links = [r for r in alvos_200 if len(r.get("links_na_resposta") or []) > 0]

    # Fallback só é medido se a execução registrou o sinal (event_ranking/usou_fallback).
    # A #81 não gravou esse campo: nesse caso a métrica fica None ("não medido"), não 0%.
    fallback_medido = any("event_ranking" in r or "usou_fallback" in r for r in resultados)
    fallbacks = [
        r
        for r in resultados
        if r.get("event_ranking") == "text_fallback" or bool(r.get("usou_fallback"))
    ]

    tempos_retrieve = [float(r["retrieve_s"]) for r in resultados if r.get("retrieve_s") is not None]
    tempos_chat = [float(r["chat_s"]) for r in resultados if r.get("chat_s") is not None]
    tempos_chat_200 = [float(r["chat_s"]) for r in sucessos_200 if r.get("chat_s") is not None]

    # Duas leituras de "até N s", cada uma com numerador e denominador da mesma população:
    # - *_200: só respostas 200 (latência percebida em respostas úteis);
    # - *_todas: todas as requisições, igual ao resumo da #81 (inclui erros rápidos, como um 502).
    ate_5s_200 = sum(1 for t in tempos_chat_200 if t <= 5.0)
    ate_7s_200 = sum(1 for t in tempos_chat_200 if t <= 7.0)
    ate_5s_todas = sum(1 for t in tempos_chat if t <= 5.0)

    def _pct(num: int, den: int) -> float:
        return round((num / den) * 100.0, 1) if den > 0 else 0.0

    return {
        "executado_em": resumo_orig.get("executado_em"),
        "git_sha": resumo_orig.get("git_sha"),
        "provider": health.get("provider", "desconhecido"),
        "model": health.get("model", "desconhecido"),
        "embedding_model": health.get("embedding_model", "desconhecido"),
        "catalog_source": health.get("catalog_source", "desconhecido"),
        "catalog_tables": health.get("catalog_tables") or [],
        "total_perguntas": total,
        "ids_perguntas": sorted(str(r.get("id")) for r in resultados),
        "ambiente_coleta": resumo_orig.get("ambiente"),
        "status_200_qtd": len(sucessos_200),
        "erros_http_qtd": len(erros_http),
        "taxa_erro_http_pct": _pct(len(erros_http), total),
        "alvos_esperados_qtd": len(alvos),
        # Hit@3 estrito (dispara alerta): só perguntas com item nomeado no gabarito.
        "hit3_qtd": len(hits),
        "hit3_denominador": len(alvos_estritos),
        "hit3_pct": _pct(len(hits), len(alvos_estritos)),
        # Aderência de fonte (informativa): não comprova relevância.
        "aderencia_fonte_qtd": len(aderentes),
        "aderencia_fonte_denominador": len(alvos_fonte),
        "aderencia_fonte_pct": _pct(len(aderentes), len(alvos_fonte)),
        "cobertura_links_qtd": len(com_links),
        "cobertura_links_denominador": len(alvos_200),
        "cobertura_links_pct": _pct(len(com_links), len(alvos_200)),
        "fallback_medido": fallback_medido,
        "fallback_qtd": len(fallbacks) if fallback_medido else None,
        "taxa_fallback_pct": _pct(len(fallbacks), total) if fallback_medido else None,
        "retrieve_mediana_s": round(statistics.median(tempos_retrieve), 3) if tempos_retrieve else 0.0,
        "chat_mediana_s": round(statistics.median(tempos_chat), 3) if tempos_chat else 0.0,
        "chat_p95_nearest_rank_s": _percentil_nearest_rank(tempos_chat, 95.0),
        "ate_5s_200_qtd": ate_5s_200,
        "ate_5s_200_pct": _pct(ate_5s_200, len(tempos_chat_200)),
        "ate_7s_200_qtd": ate_7s_200,
        "ate_7s_200_pct": _pct(ate_7s_200, len(tempos_chat_200)),
        "ate_5s_todas_qtd": ate_5s_todas,
        "ate_5s_todas_pct": _pct(ate_5s_todas, len(tempos_chat)),
    }


def agregar_logs_estruturados(eventos_log: list[dict[str, Any]]) -> dict[str, Any]:
    """Agrega eventos ``chat_response``, ``planner_fase`` e ``planner_catalogo`` sem PII."""
    por_modelo: dict[str, dict[str, Any]] = {}
    planner_fases: dict[str, dict[str, Any]] = {}
    catalogo_parcial_ou_indisponivel = 0
    catalogo_total = 0

    for bruto in eventos_log:
        ev = {k: v for k, v in bruto.items() if k in _CAMPOS_PERMITIDOS_LOG}
        tipo = ev.get("event")

        if tipo == "chat_response":
            # O backend registra model=None quando a resposta não chama o LLM (saudação,
            # pedido sem evidência, Planejador). Essas chamadas ficam numa chave própria
            # para não misturar a latência sem inferência com a do modelo.
            chave = f"{ev.get('provider') or 'desconhecido'}/{ev.get('model') or 'sem_modelo'}"
            grupo = por_modelo.setdefault(
                chave,
                {"total": 0, "status_200": 0, "erros": 0, "tempos_ms": [], "fallbacks": 0, "com_ranking": 0},
            )
            grupo["total"] += 1
            if ev.get("status_code") == 200:
                grupo["status_200"] += 1
            else:
                grupo["erros"] += 1
            if ev.get("total_elapsed_ms") is not None:
                grupo["tempos_ms"].append(float(ev["total_elapsed_ms"]))
            if "event_ranking" in ev:
                grupo["com_ranking"] += 1
            if ev.get("event_ranking") == "text_fallback":
                grupo["fallbacks"] += 1

        elif tipo == "planner_fase":
            fase = str(ev.get("fase") or "desconhecida")
            grupo = planner_fases.setdefault(
                fase, {"total": 0, "status_200": 0, "erros": 0, "tempos_ms": []}
            )
            grupo["total"] += 1
            if ev.get("status_code") == 200:
                grupo["status_200"] += 1
            else:
                grupo["erros"] += 1
            if ev.get("duracao_ms") is not None:
                grupo["tempos_ms"].append(float(ev["duracao_ms"]))

        elif tipo == "planner_catalogo":
            catalogo_total += 1
            if ev.get("origem") in {"parcial", "indisponivel"}:
                catalogo_parcial_ou_indisponivel += 1

    resumo_chat: dict[str, Any] = {}
    for chave, g in por_modelo.items():
        tempos = g["tempos_ms"]
        resumo_chat[chave] = {
            "total": g["total"],
            "status_200": g["status_200"],
            "erros": g["erros"],
            "taxa_erro_pct": round((g["erros"] / g["total"]) * 100.0, 1) if g["total"] else 0.0,
            # Logs anteriores ao campo event_ranking não medem fallback: None, não 0%.
            "taxa_fallback_pct": (
                round((g["fallbacks"] / g["total"]) * 100.0, 1) if g["com_ranking"] else None
            ),
            "mediana_ms": round(statistics.median(tempos), 1) if tempos else 0.0,
            "p95_ms": _percentil_nearest_rank(tempos, 95.0),
        }

    resumo_planner: dict[str, Any] = {}
    for fase, g in planner_fases.items():
        tempos = g["tempos_ms"]
        resumo_planner[fase] = {
            "total": g["total"],
            "status_200": g["status_200"],
            "erros": g["erros"],
            "taxa_erro_pct": round((g["erros"] / g["total"]) * 100.0, 1) if g["total"] else 0.0,
            "mediana_ms": round(statistics.median(tempos), 1) if tempos else 0.0,
            "p95_ms": _percentil_nearest_rank(tempos, 95.0),
        }

    return {
        "chat_response_por_modelo": resumo_chat,
        "planner_fase": resumo_planner,
        "planner_catalogo": {
            "total": catalogo_total,
            "degradado_qtd": catalogo_parcial_ou_indisponivel,
            "taxa_degradacao_pct": (
                round((catalogo_parcial_ou_indisponivel / catalogo_total) * 100.0, 1)
                if catalogo_total
                else 0.0
            ),
        },
    }


def avaliar_alertas_mlops(
    metricas: dict[str, Any],
    limiares: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Avalia métricas contra os limiares da política e retorna alertas estruturados."""
    cfg = limiares or POLITICA_MONITORAMENTO_MLOPS["limiares"]
    alertas: list[dict[str, Any]] = []

    amostra_min = POLITICA_MONITORAMENTO_MLOPS["amostra_minima_consultas"]
    if metricas.get("total_perguntas", 0) < amostra_min:
        alertas.append(
            {
                "codigo": "AMOSTRA_INSUFICIENTE",
                "severidade": "WARNING",
                "metrica": "total_perguntas",
                "valor_observado": metricas.get("total_perguntas", 0),
                "limiar": amostra_min,
                "acao_definida": "Completar a bateria mínima de 15 consultas antes de promover alteração.",
                "responsavel": "Frente de Dados/MLOps",
            }
        )

    denominador_hit3 = metricas.get("hit3_denominador", 0)
    if denominador_hit3 < AMOSTRA_MINIMA_HIT3_ESTRITO:
        alertas.append(
            {
                "codigo": "AMOSTRA_INSUFICIENTE_HIT3",
                "severidade": "WARNING",
                "metrica": "hit3_denominador",
                "valor_observado": denominador_hit3,
                "limiar": AMOSTRA_MINIMA_HIT3_ESTRITO,
                "acao_definida": "Incluir todas as perguntas de alvo nomeado antes de concluir sobre o Hit@3.",
                "responsavel": "Frente de Dados/MLOps",
            }
        )

    hit3_pct = float(metricas.get("hit3_pct", 0.0))
    if hit3_pct < cfg["hit3_min_pct"]:
        alertas.append(
            {
                "codigo": "DRIFT_RECUPERACAO_HIT3",
                "severidade": "CRITICAL",
                "metrica": "hit3_pct",
                "valor_observado": hit3_pct,
                "limiar": cfg["hit3_min_pct"],
                "acao_definida": (
                    "Auditar tabelas publicadas no Supabase, reexecutar coleta/saneamento "
                    "e reindexar vetores pgvector (python -m backend.embeddings)."
                ),
                "responsavel": "Frente de Dados/Catálogo + Backend RAG",
            }
        )

    links_pct = float(metricas.get("cobertura_links_pct", 0.0))
    if links_pct < cfg["cobertura_links_min_pct"]:
        sev = "CRITICAL" if links_pct < cfg["cobertura_links_critico_pct"] else "WARNING"
        alertas.append(
            {
                "codigo": "QUEDA_COBERTURA_FONTES",
                "severidade": sev,
                "metrica": "cobertura_links_pct",
                "valor_observado": links_pct,
                "limiar": cfg["cobertura_links_min_pct"],
                "acao_definida": (
                    "Verificar campo url_evento/fonte_url nos scrapers e grounding.py; "
                    "despublicar registros sem fonte válida."
                ),
                "responsavel": "Frente de Dados/Scrapers",
            }
        )

    erro_pct = float(metricas.get("taxa_erro_http_pct", 0.0))
    if erro_pct > cfg["taxa_erro_http_max_pct"]:
        alertas.append(
            {
                "codigo": "DEGRADACAO_PROVEDOR_ERROS",
                "severidade": "CRITICAL",
                "metrica": "taxa_erro_http_pct",
                "valor_observado": erro_pct,
                "limiar": cfg["taxa_erro_http_max_pct"],
                "acao_definida": (
                    "Inspecionar disponibilidade/cota do provedor LLM (DeepSeek/Ollama); "
                    "acionar failover controlado de CHAT_PROVIDER e revalidar conjunto de referência."
                ),
                "responsavel": "Frente de Infraestrutura/Backend",
            }
        )

    fallback_bruto = metricas.get("taxa_fallback_pct")
    if fallback_bruto is None:
        # Informativo: não altera status_geral. Ausência de dado não é sinal de saúde.
        alertas.append(
            {
                "codigo": "METRICA_NAO_MEDIDA",
                "severidade": "INFO",
                "metrica": "taxa_fallback_pct",
                "valor_observado": None,
                "limiar": cfg["taxa_fallback_max_pct"],
                "acao_definida": (
                    "A execução não registrou event_ranking; medir fallback a partir do log "
                    "chat_response ou de uma nova rodada que grave o campo."
                ),
                "responsavel": "Frente de Dados/MLOps",
            }
        )
    elif float(fallback_bruto) > cfg["taxa_fallback_max_pct"]:
        fallback_pct = float(fallback_bruto)
        alertas.append(
            {
                "codigo": "FALLBACK_OPERACIONAL_ALTO",
                "severidade": "WARNING",
                "metrica": "taxa_fallback_pct",
                "valor_observado": fallback_pct,
                "limiar": cfg["taxa_fallback_max_pct"],
                "acao_definida": (
                    "Verificar saúde do serviço de embeddings (ollama-demo / embeddinggemma:300m) "
                    "e latência do pgvector."
                ),
                "responsavel": "Frente de Infraestrutura/Backend",
            }
        )

    mediana_s = float(metricas.get("chat_mediana_s", 0.0))
    if mediana_s > cfg["latencia_mediana_chat_alerta_s"]:
        sev = "CRITICAL" if mediana_s > cfg["latencia_mediana_chat_critico_s"] else "WARNING"
        alertas.append(
            {
                "codigo": "DEGRADACAO_LATENCIA_MEDIANA",
                "severidade": sev,
                "metrica": "chat_mediana_s",
                "valor_observado": mediana_s,
                "limiar": cfg["latencia_mediana_chat_alerta_s"],
                "acao_definida": (
                    "Checar cold-start/réplicas no Azure Container Apps, tempo de provedor LLM "
                    "e cache de embeddings."
                ),
                "responsavel": "Frente de Infraestrutura/Backend",
            }
        )

    p95_s = float(metricas.get("chat_p95_nearest_rank_s", 0.0))
    if p95_s > cfg["latencia_p95_chat_alerta_s"]:
        sev = "CRITICAL" if p95_s > cfg["latencia_p95_chat_critico_s"] else "WARNING"
        alertas.append(
            {
                "codigo": "DEGRADACAO_LATENCIA_P95",
                "severidade": sev,
                "metrica": "chat_p95_nearest_rank_s",
                "valor_observado": p95_s,
                "limiar": cfg["latencia_p95_chat_alerta_s"],
                "acao_definida": "Avaliar cauda de latência (timeout de provedor ou fila de transporte).",
                "responsavel": "Frente de Infraestrutura/Backend",
            }
        )

    severidades = {a["severidade"] for a in alertas}
    if "CRITICAL" in severidades:
        status_geral = "CRITICAL"
    elif "WARNING" in severidades:
        status_geral = "WARNING"
    else:
        status_geral = "OK"

    acionaveis = [a for a in alertas if a["severidade"] != "INFO"]
    return {
        "status_geral": status_geral,
        "total_alertas": len(acionaveis),
        "alertas": acionaveis,
        "avisos_informativos": [a for a in alertas if a["severidade"] == "INFO"],
    }


FUSO_REFERENCIA = ZoneInfo("America/Sao_Paulo")


def _momento(valor: Any) -> datetime | None:
    """Converte ``executado_em`` em datetime com fuso. A #81 gravou hora local de Brasília sem fuso."""
    if not valor:
        return None
    try:
        momento = datetime.fromisoformat(str(valor))
    except ValueError:
        return None
    return momento if momento.tzinfo else momento.replace(tzinfo=FUSO_REFERENCIA)


def avaliar_revalidacao(
    payload_revalidacao: dict[str, Any] | None,
    *,
    incidente_em: str | None,
) -> dict[str, Any]:
    """Revalidação pós-recuperação a partir de uma MEDIÇÃO NOVA, posterior ao incidente.

    Sem execução nova o status é PENDENTE; reaproveitar a referência ou uma execução
    anterior ao incidente não conta como recuperação (status INVALIDA).
    """
    if payload_revalidacao is None:
        return {
            "status": "PENDENTE",
            "recuperado_com_sucesso": None,
            "incidente_em": incidente_em,
            "motivo": (
                "Nenhuma execução posterior à ação de recuperação foi fornecida "
                "(--revalidacao-json). Sem medição nova não há revalidação."
            ),
            "metricas": None,
            "avaliacao_alertas": None,
        }

    resumo = payload_revalidacao.get("resumo") or {}
    origem = {
        "executado_em": resumo.get("executado_em"),
        "git_sha": resumo.get("git_sha"),
        "ambiente": resumo.get("ambiente"),
        "incidente_em": incidente_em,
    }
    executado, incidente = _momento(resumo.get("executado_em")), _momento(incidente_em)
    if executado is None or incidente is None or executado <= incidente:
        return {
            **origem,
            "status": "INVALIDA",
            "recuperado_com_sucesso": None,
            "motivo": "A execução de revalidação precisa ter data e ser posterior ao incidente.",
            "metricas": None,
            "avaliacao_alertas": None,
        }

    metricas = resumir_avaliacao_referencia(payload_revalidacao)
    alertas = avaliar_alertas_mlops(metricas)
    return {
        **origem,
        "status": alertas["status_geral"],
        "recuperado_com_sucesso": alertas["status_geral"] == "OK",
        "metricas": metricas,
        "avaliacao_alertas": alertas,
    }


def executar_ensaio_drift_e_recuperacao(
    payload_baseline: dict[str, Any],
    payload_revalidacao: dict[str, Any] | None = None,
    incidente_em: str | None = None,
) -> dict[str, Any]:
    """Ciclo: Referência -> Mudança Induzida -> Alerta -> Ação -> Revalidação (medição nova).

    As degradações são simuladas sobre a referência. Por isso, por padrão, o incidente é
    datado no momento da referência: só uma execução posterior a ela pode revalidar.
    """
    metricas_ref = resumir_avaliacao_referencia(payload_baseline)
    alertas_ref = avaliar_alertas_mlops(metricas_ref)

    # Cenário A: Drift de dados / recuperação (perda de cobertura de eventos + links removidos)
    degradado_dados = copy.deepcopy(payload_baseline)
    ids_drift_dados = {"S3-01", "EV-01", "EV-03"}
    for item in degradado_dados["resultados"]:
        if item["id"] in ids_drift_dados:
            item["top3_codigos"] = ["PSS-999", "PSS-998", "PSS-997"]
            item["links_na_resposta"] = []
    metricas_drift_dados = resumir_avaliacao_referencia(degradado_dados)
    alertas_drift_dados = avaliar_alertas_mlops(metricas_drift_dados)

    # Cenário B: Degradação operacional do provedor LLM + fallback textual de embeddings
    degradado_provedor = copy.deepcopy(payload_baseline)
    ids_erro_provedor = {"S3-02", "EV-01", "CN-01"}
    ids_fallback = {"S3-01", "S3-03", "EV-03", "EV-04"}
    for item in degradado_provedor["resultados"]:
        if item["id"] in ids_erro_provedor:
            item["chat_status"] = 502
            item["links_na_resposta"] = []
        if item["id"] in ids_fallback:
            item["event_ranking"] = "text_fallback"
            item["usou_fallback"] = True
    metricas_drift_provedor = resumir_avaliacao_referencia(degradado_provedor)
    alertas_drift_provedor = avaliar_alertas_mlops(metricas_drift_provedor)

    incidente = incidente_em or (payload_baseline.get("resumo") or {}).get("executado_em")
    revalidacao = avaliar_revalidacao(payload_revalidacao, incidente_em=incidente)

    return {
        "ambiente": "simulacao_controlada_sobre_referencia_81",
        "referencia": {
            "metricas": metricas_ref,
            "avaliacao_alertas": alertas_ref,
        },
        "cenario_a_drift_dados_recuperacao": {
            "mudanca_induzida": (
                "Corrupção simulada do top-3 e remoção de links em 3 consultas com alvo "
                "(S3-01, EV-01, EV-03), simulando expiração de catálogo ou desalinhamento de embeddings."
            ),
            "metricas": metricas_drift_dados,
            "avaliacao_alertas": alertas_drift_dados,
            "acao_resposta": (
                "Reexecutar pipelines de coleta/saneamento (atualizar_eventos_sympla.yml / "
                "atualizar_cinemas.yml) e reindexar vetores (python -m backend.embeddings)."
            ),
        },
        "cenario_b_degradacao_provedor_fallback": {
            "mudanca_induzida": (
                "Injeção de 3 erros HTTP 502 adicionais (S3-02, EV-01, CN-01) e 4 fallbacks "
                "textuais (event_ranking=text_fallback), simulando instabilidade da API LLM/embeddings."
            ),
            "metricas": metricas_drift_provedor,
            "avaliacao_alertas": alertas_drift_provedor,
            "acao_resposta": (
                "Reiniciar/escalar a réplica do serviço de embeddings; se o erro persistir, "
                "rollback para a imagem aprovada (ver estrategia_rollback). Troca para uma "
                "configuração reprovada só como contingência degradada. Depois, revalidar com "
                "uma coleta nova da bateria de 15 consultas (--coletar)."
            ),
        },
        "revalidacao_pos_recuperacao": revalidacao,
    }


def definir_estrategia_rollback(configuracoes: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Escolhe o alvo de rollback pela política: a configuração aprovada mais recente.

    Configuração reprovada nos limiares nunca é alvo de rollback; no máximo é contingência
    degradada para indisponibilidade total do provedor aprovado.
    """
    avaliadas = []
    for rotulo, metricas in configuracoes.items():
        alertas = avaliar_alertas_mlops(metricas)
        avaliadas.append(
            {
                "rotulo": rotulo,
                "provider": metricas.get("provider"),
                "model": metricas.get("model"),
                "git_sha": metricas.get("git_sha"),
                "executado_em": metricas.get("executado_em"),
                "status_politica": alertas["status_geral"],
                "alertas": [a["codigo"] for a in alertas["alertas"]],
            }
        )

    aprovadas = [c for c in avaliadas if c["status_politica"] == "OK"]
    piso = datetime.min.replace(tzinfo=timezone.utc)
    alvo = max(aprovadas, key=lambda c: _momento(c["executado_em"]) or piso) if aprovadas else None

    return {
        "regra": (
            "O alvo de rollback é a configuração mais recente que passa em todos os limiares "
            "da política. Configuração reprovada nunca é alvo de rollback."
        ),
        "configuracoes_avaliadas": avaliadas,
        "alvo_rollback": alvo,
        "mecanismo": (
            f"Reimplantar a imagem do ACR construída a partir da revisão aprovada ({alvo['git_sha']}): "
            "az containerapp update --name bsbora-demo --resource-group rg-bsbora-ncus "
            "--image acrbsbora3265084.azurecr.io/bsbora:<TAG da imagem dessa revisão> -o none; "
            "em seguida, revalidar com --coletar."
            if alvo
            else "Nenhuma configuração aprovada: manter a atual, abrir incidente e não trocar às cegas."
        ),
        "pre_requisito": (
            "Rastreabilidade imagem -> revisão: o workflow deploy_acr_image.yml recebe a tag "
            "como o SHA curto do commit a partir do PR #143 (#142). Em 2026-12-10 a única imagem "
            "publicada ainda tem a tag 3265084 (construída do commit 49a1417) e não há imagem da "
            "revisão c97346e: o rollback por revisão vale para as imagens publicadas depois do merge do #143."
        ),
        "contingencia_degradada": [
            {
                **c,
                "uso": (
                    "Somente com indisponibilidade total do provedor do alvo aprovado. "
                    "Os alertas listados devem continuar ativos e a degradação deve ser comunicada; "
                    "não encerra o incidente."
                ),
            }
            for c in avaliadas
            if c["status_politica"] != "OK"
        ],
    }


class ShadowIncomparavel(ValueError):
    """Execuções que não podem ser comparadas como shadow (revisão ou consultas diferentes)."""


def avaliar_shadow(
    metricas_baseline: dict[str, Any],
    metricas_candidata: dict[str, Any],
    limiares: dict[str, float] | None = None,
    estrategia_rollback: dict[str, Any] | None = None,
    *,
    exigir_mesma_revisao: bool = False,
) -> dict[str, Any]:
    """Compara a configuração candidata com a baseline nas mesmas consultas.

    - Mesma revisão de código e mesmas consultas: ``shadow_mesma_revisao`` (só muda a
      configuração do modelo, então a diferença é atribuível a ela).
    - Revisões diferentes: ``comparativo_offline_replay``. Outras mudanças de código entre
      as revisões podem explicar parte da diferença; não é shadow no sentido estrito.
    Nenhum dos modos espelha tráfego real de usuários.
    """
    cfg = limiares or POLITICA_MONITORAMENTO_MLOPS["limiares"]
    sha_base, sha_cand = metricas_baseline.get("git_sha"), metricas_candidata.get("git_sha")
    sha_conhecido = bool(sha_base) and sha_base != "desconhecido"
    mesma_revisao = sha_conhecido and sha_base == sha_cand
    mesmas_consultas = metricas_baseline.get("ids_perguntas") == metricas_candidata.get("ids_perguntas")
    if exigir_mesma_revisao and not (mesma_revisao and mesmas_consultas):
        raise ShadowIncomparavel(
            f"Shadow exige mesma revisão e mesmas consultas: revisões {sha_base!r} x {sha_cand!r}, "
            f"mesmas consultas = {mesmas_consultas}."
        )
    modo = "shadow_mesma_revisao" if mesma_revisao and mesmas_consultas else "comparativo_offline_replay"
    baseline_aprovada = avaliar_alertas_mlops(metricas_baseline, cfg)["status_geral"] == "OK"

    criterios = {
        "hit3_nao_regrediu": metricas_candidata["hit3_pct"] >= metricas_baseline["hit3_pct"],
        "hit3_acima_do_limiar": metricas_candidata["hit3_pct"] >= cfg["hit3_min_pct"],
        "taxa_erro_dentro_do_limiar": (
            metricas_candidata["taxa_erro_http_pct"] <= cfg["taxa_erro_http_max_pct"]
        ),
        "taxa_erro_melhorou_ou_manteve": (
            metricas_candidata["taxa_erro_http_pct"] <= metricas_baseline["taxa_erro_http_pct"]
        ),
        "cobertura_links_ok": (
            metricas_candidata["cobertura_links_pct"] >= cfg["cobertura_links_min_pct"]
        ),
        "latencia_mediana_melhorou_ou_manteve": (
            metricas_candidata["chat_mediana_s"] <= metricas_baseline["chat_mediana_s"]
        ),
    }

    aprovada = all(criterios.values())
    base_med = float(metricas_baseline["chat_mediana_s"]) or 1.0
    base_p95 = float(metricas_baseline["chat_p95_nearest_rank_s"]) or 1.0

    delta_med_s = round(metricas_candidata["chat_mediana_s"] - metricas_baseline["chat_mediana_s"], 3)
    delta_med_pct = round((delta_med_s / base_med) * 100.0, 1)
    delta_p95_s = round(
        metricas_candidata["chat_p95_nearest_rank_s"] - metricas_baseline["chat_p95_nearest_rank_s"],
        3,
    )
    delta_p95_pct = round((delta_p95_s / base_p95) * 100.0, 1)
    delta_erro_pp = round(
        metricas_candidata["taxa_erro_http_pct"] - metricas_baseline["taxa_erro_http_pct"],
        1,
    )

    return {
        "modo": modo,
        "mesma_revisao": mesma_revisao,
        "mesmas_consultas": mesmas_consultas,
        "trafego_real": False,
        "interferencia_usuario": False,
        "execucoes": {
            "baseline": {"git_sha": sha_base, "executado_em": metricas_baseline.get("executado_em"),
                         "ambiente": metricas_baseline.get("ambiente_coleta") or "homologacao_local"},
            "candidata": {"git_sha": sha_cand, "executado_em": metricas_candidata.get("executado_em"),
                          "ambiente": metricas_candidata.get("ambiente_coleta") or "homologacao_local"},
        },
        "aviso_comparabilidade": (
            "Mesma revisão e mesmas consultas: a diferença é atribuível à configuração do modelo."
            if modo == "shadow_mesma_revisao"
            else "Execuções gravadas em revisões e datas diferentes: outras mudanças de código e do "
            "catálogo podem explicar parte da diferença. Não é shadow no sentido estrito."
        ),
        "amostra_consultas": metricas_candidata["total_perguntas"],
        "baseline": {
            "provider": metricas_baseline["provider"],
            "model": metricas_baseline["model"],
            "git_sha": metricas_baseline["git_sha"],
            "hit3_pct": metricas_baseline["hit3_pct"],
            "hit3_qtd_denominador": f"{metricas_baseline['hit3_qtd']}/{metricas_baseline['hit3_denominador']}",
            "aderencia_fonte_pct": metricas_baseline["aderencia_fonte_pct"],
            "taxa_erro_http_pct": metricas_baseline["taxa_erro_http_pct"],
            "cobertura_links_pct": metricas_baseline["cobertura_links_pct"],
            "chat_mediana_s": metricas_baseline["chat_mediana_s"],
            "chat_p95_nearest_rank_s": metricas_baseline["chat_p95_nearest_rank_s"],
            "ate_5s_200_pct": metricas_baseline["ate_5s_200_pct"],
            "ate_5s_todas_pct": metricas_baseline["ate_5s_todas_pct"],
        },
        "candidata": {
            "provider": metricas_candidata["provider"],
            "model": metricas_candidata["model"],
            "git_sha": metricas_candidata["git_sha"],
            "hit3_pct": metricas_candidata["hit3_pct"],
            "hit3_qtd_denominador": f"{metricas_candidata['hit3_qtd']}/{metricas_candidata['hit3_denominador']}",
            "aderencia_fonte_pct": metricas_candidata["aderencia_fonte_pct"],
            "taxa_erro_http_pct": metricas_candidata["taxa_erro_http_pct"],
            "cobertura_links_pct": metricas_candidata["cobertura_links_pct"],
            "chat_mediana_s": metricas_candidata["chat_mediana_s"],
            "chat_p95_nearest_rank_s": metricas_candidata["chat_p95_nearest_rank_s"],
            "ate_5s_200_pct": metricas_candidata["ate_5s_200_pct"],
            "ate_5s_todas_pct": metricas_candidata["ate_5s_todas_pct"],
        },
        "deltas": {
            "delta_mediana_s": delta_med_s,
            "delta_mediana_pct": delta_med_pct,
            "delta_p95_s": delta_p95_s,
            "delta_p95_pct": delta_p95_pct,
            "delta_erro_pp": delta_erro_pp,
        },
        "criterios_promocao": criterios,
        "baseline_aprovada_pela_politica": baseline_aprovada,
        "decisao": (
            "PROMOVER"
            if aprovada
            else "MANTER_BASELINE_ROLLBACK"
            if baseline_aprovada
            else "REJEITAR_CANDIDATA_SEM_ROLLBACK_APROVADO"
        ),
        "criterio_rollback": _texto_criterio_rollback(estrategia_rollback),
    }


def _texto_criterio_rollback(estrategia: dict[str, Any] | None) -> str:
    gatilho = "Se Hit@3 < 90%, taxa de erro HTTP > 10% ou cobertura de links < 85% em uma janela"
    alvo = (estrategia or {}).get("alvo_rollback")
    if not alvo:
        return f"{gatilho}: não há configuração aprovada para rollback; manter, abrir incidente e escalar."
    return (
        f"{gatilho}: voltar para {alvo['provider']}/{alvo['model']} na revisão {alvo['git_sha']} "
        "(última configuração aprovada; ver estrategia_rollback)."
    )


_URL_RE = re.compile(r"https?://[^\s)\]>\"'<]+")
CONTEXTO_CHAT_COLETA = {
    "participants": 2,
    "available_centavos": 20000,
    "origin": "Plano Piloto",
    "interests": [],
    "children": False,
    "free_dates": [],
    "occupied_slots": [],
}


def _requisitar_json(
    metodo: str, url: str, corpo: dict[str, Any] | None, timeout_s: float, abrir: Any
) -> tuple[int | None, dict[str, Any] | None, float, str | None]:
    """Retorna (status, json, segundos, tipo_de_erro). Nunca levanta exceção de rede."""
    dados = json.dumps(corpo).encode("utf-8") if corpo is not None else None
    cabecalhos = {"Content-Type": "application/json"} if dados is not None else {}
    req = Request(url, data=dados, headers=cabecalhos, method=metodo)
    t0 = time.perf_counter()
    try:
        with abrir(req, timeout=timeout_s) as resp:  # nosec B310 - URL informada pelo operador
            conteudo = json.loads(resp.read().decode("utf-8"))
            return resp.status, conteudo, round(time.perf_counter() - t0, 3), None
    except HTTPError as exc:
        return exc.code, None, round(time.perf_counter() - t0, 3), None
    except (URLError, TimeoutError, ValueError, OSError) as exc:
        # Guarda a causa (ex.: URLError:SSLCertVerificationError), sem a mensagem completa.
        causa = getattr(exc, "reason", None)
        tipo = type(exc).__name__ + (f":{type(causa).__name__}" if isinstance(causa, BaseException) else "")
        return None, None, round(time.perf_counter() - t0, 3), tipo


class AmbienteIndisponivel(RuntimeError):
    """O /api/health do ambiente não respondeu 200: a coleta não começa."""


def _links_da_resposta(corpo: dict[str, Any] | None) -> list[str]:
    if not corpo:
        return []
    # Pontuação final de frase não faz parte do link ("veja https://x.org/a.").
    links = [u.rstrip(".,;:!?") for u in _URL_RE.findall(str(corpo.get("message") or ""))]
    for chave in ("cinema_references", "place_references"):
        for ref in corpo.get(chave) or []:
            links += [str(v) for k, v in ref.items() if k.endswith("url") and v]
    return list(dict.fromkeys(links))


def coletar_bateria(
    base_url: str,
    perguntas: list[dict[str, Any]],
    *,
    git_sha_alvo: str,
    intervalo_s: float = 5.0,
    timeout_s: float = 60.0,
    abrir: Any = urlopen,
    dormir: Any = time.sleep,
) -> dict[str, Any]:
    """Roda a bateria da #81 contra um ambiente e grava no mesmo formato, com event_ranking.

    Registra só identificadores, códigos, status e tempos: o texto das respostas não é salvo.
    ``intervalo_s`` respeita o limite de requisições por minuto das rotas de IA.
    """
    url = base_url.rstrip("/")
    hoje = datetime.now(FUSO_REFERENCIA).date()
    contexto = {"month": hoje.strftime("%Y-%m"), **CONTEXTO_CHAT_COLETA}

    h_status, health, _, h_erro = _requisitar_json("GET", f"{url}/api/health", None, timeout_s, abrir)
    if h_status != 200:
        # Sem o ambiente de pé, 15 linhas de erro seriam medição do cliente, não do sistema.
        raise AmbienteIndisponivel(f"/api/health respondeu {h_status} ({h_erro or 'sem erro de rede'}).")
    # O /api/chat recusa (409) pedidos cujas tabelas diferem das da API; usa as que ela declara.
    corpo_base = {
        "catalog_source": health.get("catalog_source") or "supabase",
        "catalog_tables": health.get("catalog_tables") or None,
        "history": [],
        "context": contexto,
    }
    corpo_base = {k: v for k, v in corpo_base.items() if v is not None}
    resultados = []
    for indice, pergunta in enumerate(perguntas):
        if indice:
            dormir(intervalo_s)
        texto = pergunta["pergunta"]
        r_status, r_corpo, r_s, r_erro = _requisitar_json(
            "POST", f"{url}/api/retrieve", {"message": texto}, timeout_s, abrir
        )
        c_status, c_corpo, c_s, c_erro = _requisitar_json(
            "POST",
            f"{url}/api/chat",
            {"message": texto, **corpo_base},
            timeout_s,
            abrir,
        )
        if c_status is not None and 400 <= c_status < 500 and c_status != 429:
            # Erro de contrato do coletor, não degradação do sistema: aborta em vez de medir.
            raise AmbienteIndisponivel(
                f"/api/chat recusou a requisição da pergunta {pergunta['id']} com {c_status}; "
                "revise o corpo enviado pelo coletor."
            )
        matches = (r_corpo or {}).get("matches") or []
        resultados.append(
            {
                "id": pergunta["id"],
                "tipo": pergunta.get("tipo"),
                "espera_alvo": pergunta.get("espera_alvo"),
                "gabarito": pergunta.get("gabarito"),
                "pergunta": texto,
                "retrieve_status": r_status,
                "retrieve_s": r_s,
                "retrieve_erro_tipo": r_erro,
                "top3_codigos": [str(m.get("codigo", "")) for m in matches[:3]],
                "top3_tabelas": [str(m.get("catalog_table", "")) for m in matches[:3]],
                # Sempre presente: None (sem ranqueamento de eventos) também é uma medição.
                "event_ranking": (r_corpo or {}).get("event_ranking"),
                "chat_status": c_status,
                "chat_s": c_s,
                "chat_erro_tipo": c_erro,
                "links_na_resposta": _links_da_resposta(c_corpo),
            }
        )

    tempos = [r["chat_s"] for r in resultados]
    ate_5s = sum(1 for t in tempos if t <= 5.0)
    campos_health = (
        "status", "provider", "model", "embedding_model", "embedding_dimensions",
        "catalog_source", "catalog_tables", "retrieval", "event_ranking",
    )
    return {
        "resumo": {
            "executado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "git_sha": git_sha_alvo,
            "ambiente": url,
            "coletor": "backend.experiments.mlops_monitor_drift --coletar",
            "health": {k: (health or {}).get(k) for k in campos_health},
            "contexto_chat": contexto,
            "intervalo_s": intervalo_s,
            "total_perguntas": len(resultados),
            "status_200_qtd": sum(1 for r in resultados if r["chat_status"] == 200),
            "latencia_mediana_s": round(statistics.median(tempos), 3) if tempos else 0.0,
            "latencia_p95_s": _percentil_nearest_rank(tempos, 95.0),
            "ate_5s_qtd": ate_5s,
            "ate_5s_pct": round(ate_5s / len(tempos) * 100.0, 1) if tempos else 0.0,
        },
        "resultados": resultados,
    }


def carregar_bateria(caminho: Path) -> list[dict[str, Any]]:
    """Lê a bateria de perguntas e garante que todo alvo esperado tem regra cadastrada."""
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    perguntas = dados["perguntas"] if isinstance(dados, dict) and "perguntas" in dados else dados
    ids = [p["id"] for p in perguntas]
    if len(ids) != len(set(ids)):
        raise ValueError(f"Bateria {caminho} tem identificadores repetidos.")
    for pergunta in perguntas:
        classificar_alvo(pergunta)  # RegraAlvoAusente antes de qualquer chamada de rede
    return perguntas


def perguntas_da_referencia(payload: dict[str, Any]) -> list[dict[str, Any]]:
    campos = ("id", "tipo", "espera_alvo", "gabarito", "pergunta")
    return [{k: r.get(k) for k in campos} for r in payload.get("resultados") or []]


def consultar_saude_producao(base_url: str, timeout_s: float = 20.0) -> dict[str, Any]:
    """Executa sonda somente leitura (/api/health e /api/retrieve) na instância em produção."""
    url_limpa = base_url.rstrip("/")
    resultado: dict[str, Any] = {
        "ambiente": "producao_azure_container_apps",
        "base_url": url_limpa,
        "consultado_em_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "health_ok": False,
        "retrieve_probe_ok": False,
    }

    try:
        t0 = time.perf_counter()
        req = Request(f"{url_limpa}/api/health", method="GET")
        with urlopen(req, timeout=timeout_s) as resp:  # nosec B310 - URL explicitamente HTTPS
            corpo = json.loads(resp.read().decode("utf-8"))
            resultado["health_status_code"] = resp.status
            resultado["health_elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 1)
            resultado["health"] = corpo
            resultado["health_ok"] = resp.status == 200 and corpo.get("status") == "configured"
    except (URLError, TimeoutError, ValueError, OSError) as exc:
        resultado["health_erro_tipo"] = type(exc).__name__
        return resultado

    try:
        t1 = time.perf_counter()
        payload = json.dumps(
            {"message": "Onde fica a Catedral Metropolitana de Brasília?"}
        ).encode("utf-8")
        req_ret = Request(
            f"{url_limpa}/api/retrieve",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req_ret, timeout=timeout_s) as resp:  # nosec B310
            corpo_ret = json.loads(resp.read().decode("utf-8"))
            itens = corpo_ret.get("matches") or corpo_ret.get("results") or []
            codigos = [
                str(
                    it.get("codigo")
                    or (it.get("tour") or {}).get("codigo")
                    or it.get("id_evento")
                    or it.get("id")
                    or ""
                )
                for it in itens[:3]
            ]
            resultado["retrieve_status_code"] = resp.status
            resultado["retrieve_elapsed_ms"] = round((time.perf_counter() - t1) * 1000.0, 1)
            resultado["retrieve_method"] = corpo_ret.get("retrieval_method")
            resultado["retrieve_event_ranking"] = corpo_ret.get("event_ranking")
            resultado["retrieve_published_count"] = corpo_ret.get("published_count")
            resultado["retrieve_indexed_count"] = corpo_ret.get("indexed_count")
            resultado["retrieve_top3_codigos"] = codigos
            resultado["retrieve_hit3_catedral"] = "PSS-002" in codigos
            resultado["retrieve_probe_ok"] = resp.status == 200 and "PSS-002" in codigos
    except (URLError, TimeoutError, ValueError, OSError) as exc:
        resultado["retrieve_erro_tipo"] = type(exc).__name__

    return resultado


def motivos_de_falha(relatorio: dict[str, Any]) -> list[str]:
    """Sinais REAIS que devem falhar o CI. Cenários simulados de drift nunca entram aqui."""
    motivos: list[str] = []
    sonda = relatorio.get("sonda_producao_azure")
    if sonda is not None:
        if not sonda.get("health_ok"):
            motivos.append("SONDA_HEALTH_FALHOU")
        if not sonda.get("retrieve_probe_ok"):
            motivos.append("SONDA_RETRIEVE_FALHOU")
    atual = relatorio.get("monitoramento_atual")
    if atual is not None and atual["avaliacao_alertas"]["status_geral"] == "CRITICAL":
        motivos += [
            f"COLETA_ATUAL_{a['codigo']}"
            for a in atual["avaliacao_alertas"]["alertas"]
            if a["severidade"] == "CRITICAL"
        ]
    reval = (relatorio.get("ensaio_drift_e_recuperacao") or {}).get("revalidacao_pos_recuperacao") or {}
    if reval.get("status") in {"CRITICAL", "INVALIDA"}:
        motivos.append(f"REVALIDACAO_{reval['status']}")
    return motivos


def avaliar_coleta_atual(payload: dict[str, Any]) -> dict[str, Any]:
    """Monitoramento de uma coleta real (--coletar) do ambiente, contra a política."""
    resumo = payload.get("resumo") or {}
    metricas = resumir_avaliacao_referencia(payload)
    return {
        "executado_em": resumo.get("executado_em"),
        "git_sha": resumo.get("git_sha"),
        "ambiente": resumo.get("ambiente"),
        "metricas": metricas,
        "avaliacao_alertas": avaliar_alertas_mlops(metricas),
    }


def _obter_git_sha_atual() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT_DIR, text=True
        )
        return out.strip()
    except (subprocess.SubprocessError, OSError):
        return "desconhecido"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Executa validação MLOps (monitoramento, drift, shadow e resposta à degradação)."
    )
    parser.add_argument("--ollama-json", type=Path, default=DEFAULT_OLLAMA_PATH)
    parser.add_argument("--deepseek-json", type=Path, default=DEFAULT_DEEPSEEK_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    parser.add_argument(
        "--azure-url",
        type=str,
        default="",
        help="URL HTTPS da instância Azure Container Apps para sonda somente leitura.",
    )
    parser.add_argument(
        "--coletar",
        type=str,
        default="",
        help="URL do ambiente: roda a bateria da #81 (15 chamadas a /api/chat) e grava em --saida-coleta.",
    )
    parser.add_argument("--revisao", type=str, default="desconhecido", help="SHA implantado no ambiente coletado.")
    parser.add_argument("--saida-coleta", type=Path, default=None)
    parser.add_argument("--intervalo-s", type=float, default=5.0)
    parser.add_argument(
        "--bateria",
        type=Path,
        default=None,
        help=f"Perguntas para --coletar (padrão: as 15 da #81). Bateria ampliada: {DEFAULT_BATERIA_PATH.name}.",
    )
    parser.add_argument(
        "--revalidacao-json",
        type=Path,
        default=None,
        help="Execução nova (de --coletar) feita depois da ação de recuperação.",
    )
    parser.add_argument(
        "--shadow-baseline-json",
        type=Path,
        default=None,
        help="Coleta (--coletar) da configuração atual. Exige a mesma revisão da candidata.",
    )
    parser.add_argument(
        "--shadow-candidata-json",
        type=Path,
        default=None,
        help="Coleta (--coletar) da configuração candidata, na mesma revisão da baseline.",
    )
    parser.add_argument(
        "--coleta-atual-json",
        type=Path,
        default=None,
        help="Coleta real recente (--coletar) avaliada contra a política como sinal de monitoramento.",
    )
    parser.add_argument(
        "--falhar-em-alerta",
        action="store_true",
        help="Sai com código 1 se houver sinal REAL de falha (sonda, coleta atual ou revalidação).",
    )
    parser.add_argument(
        "--incidente-em",
        type=str,
        default=None,
        help="Momento ISO do incidente. Padrão: data da referência DeepSeek.",
    )
    args = parser.parse_args(argv)

    payload_ollama = json.loads(args.ollama_json.read_text(encoding="utf-8"))
    payload_deepseek = json.loads(args.deepseek_json.read_text(encoding="utf-8"))

    if args.coletar:
        if args.saida_coleta is None:
            parser.error("--coletar exige --saida-coleta.")
        try:
            perguntas = (
                carregar_bateria(args.bateria) if args.bateria else perguntas_da_referencia(payload_deepseek)
            )
            coleta = coletar_bateria(
                args.coletar,
                perguntas,
                git_sha_alvo=args.revisao,
                intervalo_s=args.intervalo_s,
            )
        except AmbienteIndisponivel as exc:
            print(json.dumps({"event": "mlops_coleta_abortada", "motivo": str(exc)}, ensure_ascii=False))
            return 2
        args.saida_coleta.parent.mkdir(parents=True, exist_ok=True)
        args.saida_coleta.write_text(json.dumps(coleta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"event": "mlops_coleta", **{k: coleta["resumo"][k] for k in (
            "executado_em", "git_sha", "ambiente", "total_perguntas", "status_200_qtd")}}, ensure_ascii=False))
        return 0

    payload_revalidacao = (
        json.loads(args.revalidacao_json.read_text(encoding="utf-8")) if args.revalidacao_json else None
    )

    metricas_ollama = resumir_avaliacao_referencia(payload_ollama)
    metricas_deepseek = resumir_avaliacao_referencia(payload_deepseek)

    estrategia_rollback = definir_estrategia_rollback(
        {"ollama_qwen": metricas_ollama, "deepseek_flash": metricas_deepseek}
    )
    ensaio_drift = executar_ensaio_drift_e_recuperacao(
        payload_deepseek, payload_revalidacao, incidente_em=args.incidente_em
    )
    avaliacao_shadow_res = avaliar_shadow(
        metricas_ollama, metricas_deepseek, estrategia_rollback=estrategia_rollback
    )

    if bool(args.shadow_baseline_json) != bool(args.shadow_candidata_json):
        parser.error("Informe --shadow-baseline-json e --shadow-candidata-json juntos.")
    shadow_mesma_revisao = None
    if args.shadow_baseline_json:
        try:
            shadow_mesma_revisao = avaliar_shadow(
                resumir_avaliacao_referencia(json.loads(args.shadow_baseline_json.read_text(encoding="utf-8"))),
                resumir_avaliacao_referencia(json.loads(args.shadow_candidata_json.read_text(encoding="utf-8"))),
                estrategia_rollback=estrategia_rollback,
                exigir_mesma_revisao=True,
            )
        except ShadowIncomparavel as exc:
            parser.error(str(exc))

    # Demonstração de agregação de logs estruturados (chat_response + planner_fase + planner_catalogo)
    amostra_logs = [
        {
            "event": "chat_response",
            "request_id": "req-001",
            "provider": metricas_deepseek["provider"],
            "model": metricas_deepseek["model"],
            "status_code": r["chat_status"],
            "total_elapsed_ms": round(float(r["chat_s"]) * 1000.0, 1),
            "model_called": True,
        }
        for r in payload_deepseek["resultados"]
    ] + [
        {
            "event": "planner_fase",
            "request_id": "req-plan-001",
            "fase": "planejar",
            "status_code": 200,
            "duracao_ms": 4820.0,
        },
        {
            "event": "planner_catalogo",
            "request_id": "req-plan-001",
            "origem": "completo",
        },
    ]
    agregacao_logs = {
        "origem": (
            "amostra_sintetica: eventos montados a partir da referência da #81 para demonstrar a "
            "agregação; não são logs coletados da Azure."
        ),
        **agregar_logs_estruturados(amostra_logs),
    }

    monitoramento_atual = (
        avaliar_coleta_atual(json.loads(args.coleta_atual_json.read_text(encoding="utf-8")))
        if args.coleta_atual_json
        else None
    )

    sonda_producao: dict[str, Any] | None = None
    if args.azure_url:
        sonda_producao = consultar_saude_producao(args.azure_url)

    relatorio = {
        "issue": 131,
        "executado_em_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_sha_execucao": _obter_git_sha_atual(),
        "politica_monitoramento": POLITICA_MONITORAMENTO_MLOPS,
        "resumo_modelos_referencia": {
            "ollama_baseline": {
                "metricas": metricas_ollama,
                "avaliacao_alertas": avaliar_alertas_mlops(metricas_ollama),
            },
            "deepseek_candidata_promovida": {
                "metricas": metricas_deepseek,
                "avaliacao_alertas": avaliar_alertas_mlops(metricas_deepseek),
            },
        },
        "agregacao_logs_estruturados": agregacao_logs,
        "monitoramento_atual": monitoramento_atual,
        "ensaio_drift_e_recuperacao": ensaio_drift,
        "avaliacao_shadow": avaliacao_shadow_res,
        "avaliacao_shadow_mesma_revisao": shadow_mesma_revisao,
        "estrategia_rollback": estrategia_rollback,
        "sonda_producao_azure": sonda_producao,
    }

    falhas = motivos_de_falha(relatorio)
    relatorio["sinais_reais_de_falha"] = falhas

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(relatorio, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # Emite resumo estruturado em stdout e (quando em CI) em GITHUB_STEP_SUMMARY
    resumo_stdout = {
        "event": "mlops_drift_validation",
        "git_sha": relatorio["git_sha_execucao"],
        "baseline_status": ensaio_drift["referencia"]["avaliacao_alertas"]["status_geral"],
        "drift_dados_status": ensaio_drift["cenario_a_drift_dados_recuperacao"][
            "avaliacao_alertas"
        ]["status_geral"],
        "drift_provedor_status": ensaio_drift["cenario_b_degradacao_provedor_fallback"][
            "avaliacao_alertas"
        ]["status_geral"],
        "revalidacao_status": ensaio_drift["revalidacao_pos_recuperacao"]["status"],
        "alvo_rollback": (estrategia_rollback["alvo_rollback"] or {}).get("git_sha"),
        "shadow_modo": avaliacao_shadow_res["modo"],
        "shadow_decisao": avaliacao_shadow_res["decisao"],
        "shadow_mesma_revisao_decisao": shadow_mesma_revisao["decisao"] if shadow_mesma_revisao else None,
        "producao_health_ok": sonda_producao["health_ok"] if sonda_producao else None,
        "producao_retrieve_ok": sonda_producao["retrieve_probe_ok"] if sonda_producao else None,
        "coleta_atual_status": (
            monitoramento_atual["avaliacao_alertas"]["status_geral"] if monitoramento_atual else None
        ),
        "sinais_reais_de_falha": falhas,
    }
    print(json.dumps(resumo_stdout, ensure_ascii=False))

    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        linhas = [
            "## Monitoramento MLOps e Detecção de Drift (#131)",
            f"- Revisão: `{relatorio['git_sha_execucao']}`",
            f"- Referência (DeepSeek): `{resumo_stdout['baseline_status']}`",
            f"- Drift de dados induzido: `{resumo_stdout['drift_dados_status']}`",
            f"- Degradação de provedor induzida: `{resumo_stdout['drift_provedor_status']}`",
            f"- Revalidação pós-recuperação: `{resumo_stdout['revalidacao_status']}`",
            f"- Comparativo `qwen2.5:3b` -> `deepseek-flash` ({resumo_stdout['shadow_modo']}): "
            f"`{resumo_stdout['shadow_decisao']}`",
            f"- Shadow na mesma revisão: `{resumo_stdout['shadow_mesma_revisao_decisao'] or 'não executado'}`",
            f"- Alvo de rollback (revisão aprovada): `{resumo_stdout['alvo_rollback']}`",
            "",
            "### Sinais reais (decidem o resultado do workflow)",
            f"- Sonda de produção: health `{resumo_stdout['producao_health_ok']}`, "
            f"retrieve `{resumo_stdout['producao_retrieve_ok']}`",
            f"- Coleta atual da bateria: `{resumo_stdout['coleta_atual_status'] or 'não executada'}`",
            f"- Falhas: `{', '.join(falhas) or 'nenhuma'}`",
            "",
            "_Os cenários de drift acima são simulados e nunca falham o workflow._",
        ]
        with open(step_summary, "a", encoding="utf-8") as fh:
            fh.write("\n".join(linhas) + "\n")

    return 1 if args.falhar_em_alerta and falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
