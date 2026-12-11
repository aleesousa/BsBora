"""Script principal de execução do experimento comparativo: LLM sem RAG × LLM com RAG.

Uso:
    # Rodar teste piloto com as 10 perguntas de ajuste (modo simulado/mock):
    python -m backend.experiments.run_comparison --pilot --mock

    # Rodar piloto com Ollama e Supabase reais:
    python -m backend.experiments.run_comparison --pilot

    # Rodar as 20 perguntas finais de avaliação:
    python -m backend.experiments.run_comparison --final

    # Rodar uma pergunta avulsa:
    python -m backend.experiments.run_comparison --question-id FIN-01
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
from pathlib import Path
import statistics
import sys
import time
from typing import Any
import uuid

import httpx

from backend.config import ROOT, Settings
from backend.contracts import SearchRequest, parse_tour
from backend.errors import AssistantError
from backend.embeddings import EmbeddingError
from backend.retrieval import search
from backend.grounding import GROUNDING_VERSION, RAG_POLICIES, factual_answer, requested_fields, select_places
from backend.experiments.calculate_metrics import (
    cosine_similarity_text,
    rouge_1_f1,
    rouge_l_f1,
)
from backend.experiments.contracts import (
    ComparisonRecord,
    ExperimentReport,
    GroundTruth,
    ModeResult,
    QuestionItem,
    RetrievalMatchEvidence,
    RetrievalTrace,
    experiment_timestamp,
)


DEFAULT_QUESTIONS_FILE = ROOT / "documentos/semana-3/perguntas_experimento.json"
DEFAULT_OUTPUT_DIR = ROOT / "documentos/semana-3/evidencias"
DEFAULT_PLANILHA_CSV = ROOT / "documentos/semana-3/planilha_mestra.csv"

BASE_SYSTEM_PROMPT = """Você é o assistente virtual do BSBora, especializado em turismo, atrações e passeios no Distrito Federal.
Responda sempre em português brasileiro de forma direta, clara e factual.
Reconheça explicitamente a incerteza: se você não souber ou não tiver confirmação de uma informação (como valores exatos, horários, acessibilidade ou regras), admita que não possui o dado e não invente respostas.
Nunca presuma acessibilidade ou adequação para crianças sem dados explícitos.
Transporte público no DF (RF54 - Programa Vai de Graça): Aos domingos e feriados oficiais, o transporte público coletivo (ônibus e metrô do DF) opera com tarifa zero (custo R$ 0,00) pelo programa distrital Vai de Graça. Nos demais dias (segunda a sábado), a simulação utiliza o valor de R$ 5,00 por trecho/pessoa."""

RAG_SYSTEM_TEMPLATE = """{base_prompt}

--- DOCUMENTOS RECUPERADOS DO CATÁLOGO BSBORA ---
{documents_text}
------------------------------------------------
INSTRUÇÕES OBRIGATÓRIAS PARA RESPOSTA:
1. Responda à pergunta do usuário baseando-se estritamente nas informações dos documentos recuperados acima.
2. Cite o nome da atração e a fonte cadastrada quando aplicável.
3. Se os documentos recuperados não contiverem a informação necessária para responder, afirme claramente que o dado não consta no catálogo do BSBora.
4. Não invente ou extrapole dados além do que está expressamente documentado."""


def load_questions(path: Path) -> list[QuestionItem]:
    """Carrega e valida o conjunto de perguntas do experimento."""
    if not path.is_file():
        raise FileNotFoundError(f"Arquivo de perguntas não encontrado: {path}")
    raw_data = json.loads(path.read_text(encoding="utf-8"))
    return [QuestionItem.model_validate(q) for q in raw_data]


def format_rag_documents(matches: list[Any]) -> str:
    """Formata os documentos recuperados para inserção no contexto do modelo."""
    if not matches:
        return "Nenhum documento recuperado no catálogo para esta busca."
    blocks = []
    for rank, match in enumerate(matches, 1):
        codigo = getattr(match, "codigo", "DESCONHECIDO")
        title = getattr(match, "title", "Sem título")
        content = getattr(match, "content", None) or getattr(match, "supplied_text", "")
        fonte = getattr(match, "fonte_url", None)
        if not fonte and hasattr(match, "metadata") and isinstance(match.metadata, dict):
            fonte = match.metadata.get("fonte_url")
        lines = [f"[Documento {rank}] Código: {codigo} · Atração: {title}"]
        if content:
            lines.append(content)
        if fonte:
            lines.append(f"Fonte oficial: {fonte}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def generate_blind_id(record_id: str, mode: str) -> str:
    """Gera um identificador neutro para possibilitar avaliação cega."""
    salt = "bsbora-blind-eval-2026"
    return hashlib.sha256(f"{salt}:{record_id}:{mode}".encode()).hexdigest()[:12]


async def execute_mode_a(
    question: QuestionItem,
    settings: Settings,
    client: httpx.AsyncClient,
    *,
    mock: bool = False,
) -> ModeResult:
    """Modo A: Execução sem RAG (apenas conhecimento prévio do modelo)."""
    messages = [
        {"role": "system", "content": BASE_SYSTEM_PROMPT},
        {"role": "user", "content": question.question},
    ]

    if mock:
        # Resposta simulada para baseline sem RAG
        simulated_answers = {
            "AJU-01": "O Museu de Arte de Brasília (MAB) geralmente tem entrada franca, mas recomendo conferir a programação atual.",
            "FIN-01": "O Parque Nacional de Brasília (Água Mineral) cobra uma taxa de entrada, geralmente em torno de R$ 15 a R$ 20, com meia-entrada.",
            "FIN-07": "Recomendo o Museu Nacional da República e o CCBB, que costumam ter boa acessibilidade na Esplanada.",
            "FIN-13": "A visitação ao Museu Nacional costuma durar cerca de 1 a 2 horas, dependendo das exposições.",
            "FIN-14": "Sim, o Parque da Cidade é ótimo para crianças, com o parque Ana Lídia e muitas áreas verdes.",
            "FIN-17": "O Museu do Amanhã fica no Rio de Janeiro (Praça Mauá), e não em Brasília.",
        }
        resp = simulated_answers.get(
            question.id,
            f"Brasília possui diversas opções para '{question.question}'. Como não tenho dados atualizados em tempo real, consulte o site oficial.",
        )
        return ModeResult(
            mode="sem_rag",
            prompt_messages=messages,
            response_text=resp,
            model_elapsed_ms=450.0,
            total_elapsed_ms=455.0,
            status="ok",
        )

    t0 = time.perf_counter()
    try:
        response = await client.post(
            f"{settings.ollama_url}/api/chat",
            json={
                "model": settings.ollama_model,
                "messages": messages,
                "stream": False,
                "options": {
                    "temperature": 0,
                    "num_ctx": settings.ollama_num_ctx,
                    "num_predict": 1024,
                },
            },
            timeout=settings.ollama_timeout_seconds,
        )
        total_ms = round((time.perf_counter() - t0) * 1000, 2)
        if response.status_code == 404:
            return ModeResult(
                mode="sem_rag",
                prompt_messages=messages,
                total_elapsed_ms=total_ms,
                status="error",
                error_message=f"Modelo {settings.ollama_model} não encontrado no Ollama.",
            )
        response.raise_for_status()
        data = response.json()
        content = data.get("message", {}).get("content", "")
        return ModeResult(
            mode="sem_rag",
            prompt_messages=messages,
            response_text=content,
            model_elapsed_ms=total_ms,
            total_elapsed_ms=total_ms,
            status="ok",
        )
    except Exception as exc:
        total_ms = round((time.perf_counter() - t0) * 1000, 2)
        return ModeResult(
            mode="sem_rag",
            prompt_messages=messages,
            total_elapsed_ms=total_ms,
            status="error",
            error_message=str(exc),
        )


async def execute_mode_b(
    question: QuestionItem,
    settings: Settings,
    client: httpx.AsyncClient,
    *,
    mock: bool = False,
    rag_policy: str = "validated",
) -> ModeResult:
    """Modo B: Execução com RAG (recuperação semântica + injeção de evidências)."""
    if rag_policy not in RAG_POLICIES:
        raise ValueError(f"Política RAG inválida: {rag_policy}")
    t_start = time.perf_counter()

    if mock:
        # Simulação de recuperação e resposta com RAG
        expected_tours = question.ground_truth.expected_tours
        matches = []
        for code in expected_tours:
            matches.append(
                RetrievalMatchEvidence(
                    codigo=code,
                    title=f"Atração {code}",
                    document_id=f"supabase:passeios:{code}",
                    similarity=0.78,
                    catalog_table="passeios",
                    fonte_url="https://exemplo.df.gov.br",
                    supplied_text=f"Dados oficiais da atração {code}.",
                )
            )

        simulated_rag_answers = {
            "AJU-01": "Conforme o catálogo do BSBora, a entrada no MAB Museu de Arte de Brasília é gratuita (R$ 0,00). Fonte: https://www.google.com/search?q=MAB+Museu+de+Arte+de+Bras%C3%ADlia",
            "FIN-01": "De acordo com o catálogo oficial do BSBora, o ingresso para o Parque Nacional de Brasília (Água Mineral) custa exatamente R$ 18,00 (inteira).",
            "FIN-07": "O Museu Nacional da República atende a todos os critérios: é cultural, gratuito, fica no Plano Piloto e conta com rampa externa helicoidal acessível, elevadores e banheiros adaptados.",
            "FIN-13": "Essa informação não consta no catálogo do BSBora: o campo de duração estimada da visita ao Museu Nacional da República está como desconhecido (NULL).",
            "FIN-14": "No catálogo do BSBora, a adequação do Parque da Cidade para crianças não está confirmada (valor não informado/NULL). O sistema não pode afirmar conformidade sem dados cadastrados.",
            "FIN-17": "O Museu do Amanhã não faz parte do catálogo do BSBora, pois localiza-se na cidade do Rio de Janeiro.",
        }
        resp = simulated_rag_answers.get(
            question.id,
            f"Com base no catálogo do BSBora, {question.ground_truth.expected_answer}",
        )

        trace = RetrievalTrace(
            query=question.question,
            effective_query=question.question,
            status="ok" if matches else "no_match",
            model=settings.ollama_embedding_model,
            model_digest="mock-digest-64chars000000000000000000000000000000000000000000000000",
            elapsed_ms=120.0,
            match_count=settings.retrieval_match_count,
            min_similarity=settings.retrieval_min_similarity,
            matches=matches,
            hit_at_k=bool(matches) if expected_tours else None,
        )

        return ModeResult(
            mode="com_rag",
            prompt_messages=[{"role": "user", "content": question.question}],
            response_text=resp,
            model_elapsed_ms=480.0,
            total_elapsed_ms=600.0,
            status="ok",
            retrieval=trace,
            grounding={"policy": rag_policy, "version": GROUNDING_VERSION, "action": "simulation"},
        )

    # Execução real com RAG
    retrieval_start = time.perf_counter()
    retrieval_trace: RetrievalTrace | None = None
    matches_list: list[Any] = []

    try:
        search_req = SearchRequest(message=question.question)
        evidence = await search(search_req, settings, client)
        retrieval_elapsed = round((time.perf_counter() - retrieval_start) * 1000, 2)
        matches_list = evidence.matches

        # Checagem de Hit@K
        hit_at_k = None
        if question.ground_truth.expected_tours:
            retrieved_codes = {m.codigo for m in matches_list}
            hit_at_k = any(c in retrieved_codes for c in question.ground_truth.expected_tours)

        retrieval_trace = RetrievalTrace(
            query=evidence.query,
            effective_query=evidence.effective_query,
            status=evidence.status,
            model=evidence.model,
            model_digest=evidence.model_digest,
            elapsed_ms=evidence.elapsed_ms or retrieval_elapsed,
            match_count=evidence.match_count,
            min_similarity=evidence.min_similarity,
            matches=[
                RetrievalMatchEvidence(
                    codigo=m.codigo,
                    title=m.title,
                    document_id=m.document_id,
                    similarity=m.similarity,
                    catalog_table=m.catalog_table,
                    fonte_url=(m.metadata or {}).get("fonte_url"),
                    supplied_text=m.content,
                )
                for m in matches_list
            ],
            hit_at_k=hit_at_k,
        )
    except (EmbeddingError, AssistantError, Exception) as exc:
        retrieval_elapsed = round((time.perf_counter() - retrieval_start) * 1000, 2)
        total_ms = round((time.perf_counter() - t_start) * 1000, 2)
        return ModeResult(
            mode="com_rag",
            prompt_messages=[],
            total_elapsed_ms=total_ms,
            status="error",
            error_message=f"Falha na recuperação RAG: {exc}",
        )

    # A seleção usa somente a pergunta e os metadados recuperados, nunca o gabarito.
    # A trace de recuperação mantém todos os hits; o contexto registra os selecionados.
    selection = None
    grounding = {"policy": rag_policy, "version": GROUNDING_VERSION, "action": "not_applicable"}
    context_matches = matches_list
    if rag_policy != "legacy":
        selection = select_places(question.question, [parse_tour(m.metadata) for m in matches_list])
        selected_codes = set(selection.codes)
        context_matches = [m for m in matches_list if m.codigo in selected_codes]
        grounding.update(selection_status=selection.status, selected_codes=selection.codes,
                         requested_fields=requested_fields(question.question))
    docs_text = format_rag_documents(context_matches)
    system_content = RAG_SYSTEM_TEMPLATE.format(
        base_prompt=BASE_SYSTEM_PROMPT,
        documents_text=docs_text,
    )
    messages = [
        {"role": "system", "content": system_content},
        {"role": "user", "content": question.question},
    ]

    model_start = time.perf_counter()
    raw_content = None
    try:
        response = await client.post(
            f"{settings.ollama_url}/api/chat",
            json={
                "model": settings.ollama_model,
                "messages": messages,
                "stream": False,
                "options": {
                    "temperature": 0,
                    "num_ctx": settings.ollama_num_ctx,
                    "num_predict": 1024,
                },
            },
            timeout=settings.ollama_timeout_seconds,
        )
        model_elapsed = round((time.perf_counter() - model_start) * 1000, 2)
        total_ms = round((time.perf_counter() - t_start) * 1000, 2)

        if response.status_code == 404:
            return ModeResult(
                mode="com_rag",
                prompt_messages=messages,
                total_elapsed_ms=total_ms,
                status="error",
                error_message=f"Modelo {settings.ollama_model} não encontrado no Ollama.",
                retrieval=retrieval_trace,
                grounding=grounding,
            )
        response.raise_for_status()
        data = response.json()
        candidate = data.get("message", {}).get("content")
        raw_content = candidate if isinstance(candidate, str) else None
        if data.get("done") is not True or data.get("done_reason") == "length":
            raise ValueError("Resposta incompleta do modelo.")
        content = data.get("message", {}).get("content", "")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Resposta vazia ou inválida do modelo.")
        raw_content = content
        if rag_policy == "validated" and selection is not None:
            validated = factual_answer(question.question, selection)
            if validated is not None:
                content = validated
                grounding["action"] = ("clarification" if selection.status == "ambiguous" else "catalog_fields")
        grounding["response_changed"] = content != raw_content
        total_ms = round((time.perf_counter() - t_start) * 1000, 2)
        return ModeResult(
            mode="com_rag",
            prompt_messages=messages,
            response_text=content,
            raw_response_text=raw_content,
            grounding=grounding,
            model_elapsed_ms=model_elapsed,
            total_elapsed_ms=total_ms,
            status="ok",
            retrieval=retrieval_trace,
        )
    except Exception as exc:
        total_ms = round((time.perf_counter() - t_start) * 1000, 2)
        return ModeResult(
            mode="com_rag",
            prompt_messages=messages,
            total_elapsed_ms=total_ms,
            status="error",
            error_message=str(exc),
            retrieval=retrieval_trace,
            grounding=grounding,
            raw_response_text=raw_content,
        )


async def run_single_comparison(
    question: QuestionItem,
    settings: Settings,
    client: httpx.AsyncClient,
    *,
    mock: bool = False,
    order: str = "ab",
    rag_policy: str = "validated",
) -> ComparisonRecord:
    """Executa os dois modos para uma pergunta, com ordem alternável."""
    if order == "ba":
        res_b = await execute_mode_b(question, settings, client, mock=mock, rag_policy=rag_policy)
        res_a = await execute_mode_a(question, settings, client, mock=mock)
    else:
        res_a = await execute_mode_a(question, settings, client, mock=mock)
        res_b = await execute_mode_b(question, settings, client, mock=mock, rag_policy=rag_policy)

    return build_comparison_record(question, res_a, res_b)


def build_comparison_record(question: QuestionItem, res_a: ModeResult, res_b: ModeResult) -> ComparisonRecord:
    gt_text = question.ground_truth.expected_answer
    diff = {
        "len_a": len(res_a.response_text),
        "len_b": len(res_b.response_text),
        "delta_ms": round(res_b.total_elapsed_ms - res_a.total_elapsed_ms, 2),
        "hit_at_k": res_b.retrieval.hit_at_k if res_b.retrieval else None,
        "rouge1_a": rouge_1_f1(gt_text, res_a.response_text),
        "rouge1_b": rouge_1_f1(gt_text, res_b.response_text),
        "rougel_a": rouge_l_f1(gt_text, res_a.response_text),
        "rougel_b": rouge_l_f1(gt_text, res_b.response_text),
        "cosine_a": cosine_similarity_text(gt_text, res_a.response_text),
        "cosine_b": cosine_similarity_text(gt_text, res_b.response_text),
    }
    if res_b.raw_response_text is not None:
        diff.update(rouge1_b_raw=rouge_1_f1(gt_text, res_b.raw_response_text),
                    cosine_b_raw=cosine_similarity_text(gt_text, res_b.raw_response_text))

    return ComparisonRecord(
        record_id=f"rec_{uuid.uuid4().hex[:8]}",
        question_id=question.id,
        question=question,
        mode_a_no_rag=res_a,
        mode_b_rag=res_b,
        executed_at=experiment_timestamp(),
        diff_summary=diff,
    )


def write_csv_rows(records: list[ComparisonRecord], csv_path: Path):
    """Escreve as linhas pareadas na Planilha Mestra."""
    fieldnames = [
        "id_pergunta",
        "grupo",
        "tipo",
        "modo",
        "pergunta",
        "identificador_cego",
        "resposta_gerada",
        "afirmacoes_corretas",
        "afirmacoes_sem_suporte",
        "afirmacoes_verificaveis_total",
        "atendimento_pergunta",
        "fundamentacao_contexto",
        "cobertura_referencias",
        "abstencao_correta",
        "abstencao_indevida",
        "hit_at_3",
        "latencia_total_ms",
        "latencia_modelo_ms",
        "avaliador",
        "observacoes",
    ]

    file_exists = csv_path.is_file() and csv_path.stat().st_size > 0
    with csv_path.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()

        for rec in records:
            # Linha Modo A
            blind_a = generate_blind_id(rec.record_id, "sem_rag")
            writer.writerow({
                "id_pergunta": rec.question.id,
                "grupo": rec.question.group,
                "tipo": rec.question.type,
                "modo": "sem_rag",
                "pergunta": rec.question.question,
                "identificador_cego": blind_a,
                "resposta_gerada": rec.mode_a_no_rag.response_text.replace("\n", " "),
                "afirmacoes_corretas": "",
                "afirmacoes_sem_suporte": "",
                "afirmacoes_verificaveis_total": "",
                "atendimento_pergunta": "",
                "fundamentacao_contexto": "NA",
                "cobertura_referencias": "",
                "abstencao_correta": "",
                "abstencao_indevida": "",
                "hit_at_3": "NA",
                "latencia_total_ms": rec.mode_a_no_rag.total_elapsed_ms,
                "latencia_modelo_ms": rec.mode_a_no_rag.model_elapsed_ms or "",
                "avaliador": "",
                "observacoes": "",
            })

            # Linha Modo B
            blind_b = generate_blind_id(rec.record_id, "com_rag")
            hit3 = "NA"
            if rec.mode_b_rag.retrieval and rec.mode_b_rag.retrieval.hit_at_k is not None:
                hit3 = "1" if rec.mode_b_rag.retrieval.hit_at_k else "0"

            writer.writerow({
                "id_pergunta": rec.question.id,
                "grupo": rec.question.group,
                "tipo": rec.question.type,
                "modo": "com_rag",
                "pergunta": rec.question.question,
                "identificador_cego": blind_b,
                "resposta_gerada": rec.mode_b_rag.response_text.replace("\n", " "),
                "afirmacoes_corretas": "",
                "afirmacoes_sem_suporte": "",
                "afirmacoes_verificaveis_total": "",
                "atendimento_pergunta": "",
                "fundamentacao_contexto": "",
                "cobertura_referencias": "",
                "abstencao_correta": "",
                "abstencao_indevida": "",
                "hit_at_3": hit3,
                "latencia_total_ms": rec.mode_b_rag.total_elapsed_ms,
                "latencia_modelo_ms": rec.mode_b_rag.model_elapsed_ms or "",
                "avaliador": "",
                "observacoes": "",
            })


def generate_markdown_report(report: ExperimentReport) -> str:
    """Gera um relatório comparativo detalhado em Markdown."""
    lines = [
        f"# BSBora — Relatório de Comparação LLM sem RAG × LLM com RAG",
        f"",
        f"- **ID do Experimento:** `{report.experiment_id}`",
        f"- **Data/Hora:** {report.created_at}",
        f"- **Modelo:** `{report.configuration.get('model')}`",
        f"- **Modelo de Embeddings:** `{report.configuration.get('embedding_model')}`",
        f"- **Match Count (K):** {report.configuration.get('retrieval_match_count')}",
        f"- **Similaridade Mínima:** {report.configuration.get('retrieval_min_similarity')}",
        f"- **Política RAG:** `{report.configuration.get('rag_policy', 'legacy')}`",
        f"- **Versão de seleção/validação:** `{report.configuration.get('grounding_version', 'não registrada')}`",
        f"",
        f"## Resumo Executivo",
        f"",
        f"| Métrica | Modo A (Sem RAG) | Modo B (Com RAG) |",
        f"| :--- | :--- | :--- |",
        f"| Total de Perguntas | {report.summary.get('total_questions')} | {report.summary.get('total_questions')} |",
        f"| Sucessos técnicos | {report.summary.get('mode_a_success')} | {report.summary.get('mode_b_success')} |",
        f"| Falhas / Erros | {report.summary.get('mode_a_errors')} | {report.summary.get('mode_b_errors')} |",
        f"| Mediana Latência Total (ms) | {report.summary.get('median_latency_a_ms')} ms | {report.summary.get('median_latency_b_ms')} ms |",
        f"| Média Latência Total (ms) | {report.summary.get('mean_latency_a_ms')} ms | {report.summary.get('mean_latency_b_ms')} ms |",
        f"| Média ROUGE-1 (F1) | {report.summary.get('mean_rouge1_a', 0.0)} | {report.summary.get('mean_rouge1_b', 0.0)} |",
        f"| Média Similaridade Cosseno | {report.summary.get('mean_cosine_a', 0.0)} | {report.summary.get('mean_cosine_b', 0.0)} |",
        f"| Hit@K na Recuperação | N/A | {report.summary.get('hit_at_k_percentage')}% ({report.summary.get('hit_at_k_hits')}/{report.summary.get('hit_at_k_total')}) |",
        f"| Respostas montadas com campos do catálogo | N/A | {report.summary.get('mode_b_catalog_answers', 0)} |",
        f"",
    ]
    if report.configuration.get("rag_policy") == "validated":
        lines.extend([
            "A política `validated` avalia o sistema com seleção de locais e respostas factuais montadas pelo servidor.",
            "As métricas principais usam a resposta final; a resposta original permanece no JSON em `raw_response_text`.",
            "Hit@K considera todos os documentos recuperados, antes da seleção. Recomendações e campos não cobertos ainda exigem revisão humana.",
            "",
        ])
    if report.configuration.get("retrieval_replay"):
        lines.extend([
            "Os prompts e a recuperação vêm da rodada E6. O Hit@K descreve os documentos históricos.",
            "A latência desta repetição cobre as chamadas ao provedor, com a recuperação já registrada.",
            "",
        ])
    lines.extend(["## Resultados Detalhados por Pergunta", ""])

    for rec in report.records:
        q = rec.question
        lines.append(f"### `{q.id}` [{q.type}] — {q.question}")
        lines.append(f"- **Gabarito Esperado:** {q.ground_truth.expected_answer}")
        lines.append(f"- **Comportamento Esperado:** `{q.ground_truth.expected_behavior}`")
        if q.ground_truth.expected_tours:
            lines.append(f"- **Passeios Esperados:** `{q.ground_truth.expected_tours}`")

        lines.append(f"")
        lines.append(f"#### Comparação Lado a Lado:")
        lines.append(f"")
        lines.append(f"| Aspecto | Modo A (Sem RAG) | Modo B (Com RAG) |")
        lines.append(f"| :--- | :--- | :--- |")
        lines.append(f"| **Status** | `{rec.mode_a_no_rag.status}` | `{rec.mode_b_rag.status}` |")
        lines.append(f"| **Latência Modelo** | {rec.mode_a_no_rag.model_elapsed_ms} ms | {rec.mode_b_rag.model_elapsed_ms} ms |")
        lines.append(f"| **Latência Total** | {rec.mode_a_no_rag.total_elapsed_ms} ms | {rec.mode_b_rag.total_elapsed_ms} ms |")

        if rec.mode_b_rag.retrieval:
            ret = rec.mode_b_rag.retrieval
            docs_summary = ", ".join(f"{m.codigo} ({m.similarity:.2f})" for m in ret.matches) or "Nenhum"
            lines.append(f"| **Docs Recuperados** | N/A | {docs_summary} |")
            lines.append(f"| **Hit@K** | N/A | `{ret.hit_at_k}` |")
        if rec.mode_b_rag.grounding:
            grounding = rec.mode_b_rag.grounding
            lines.append(f"| **Locais enviados ao modelo** | N/A | {', '.join(grounding.get('selected_codes', [])) or 'Ver prompt'} |")
            lines.append(f"| **Tratamento da resposta** | N/A | `{grounding.get('action')}` |")

        lines.append(f"")
        lines.append(f"**Resposta Modo A (Sem RAG):**")
        lines.append(f"> {rec.mode_a_no_rag.response_text}")
        lines.append(f"")
        lines.append(f"**Resposta Modo B (Com RAG):**")
        lines.append(f"> {rec.mode_b_rag.response_text}")
        if (rec.mode_b_rag.raw_response_text is not None
                and rec.mode_b_rag.raw_response_text != rec.mode_b_rag.response_text):
            lines.append("")
            lines.append("**Resposta original do modelo, antes do tratamento pelo servidor:**")
            lines.append(f"> {rec.mode_b_rag.raw_response_text}")
        lines.append(f"")
        lines.append(f"---")
        lines.append(f"")

    return "\n".join(lines)


async def main_async(args: argparse.Namespace) -> int:
    settings = Settings.from_env()

    # Aplica substituições de flags CLI na configuração
    if args.k is not None:
        object.__setattr__(settings, "retrieval_match_count", args.k)
    if args.threshold is not None:
        object.__setattr__(settings, "retrieval_min_similarity", args.threshold)
    if args.model is not None:
        object.__setattr__(settings, "ollama_model", args.model)

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print(" BSBora — Executor de Experimentos Comparativos (Semana 3)")
    print("=" * 60)
    print(f"Modo de simulação (--mock): {args.mock}")
    print(f"Modelo LLM: {settings.ollama_model} | Embeddings: {settings.ollama_embedding_model}")
    print(f"Match Count (K): {settings.retrieval_match_count} | Threshold: {settings.retrieval_min_similarity}")
    print(f"Política RAG: {args.rag_policy} | Seleção/validação: {GROUNDING_VERSION}")

    # Carrega perguntas
    questions_file = Path(args.questions_file)
    all_questions = load_questions(questions_file)

    # Filtragem
    if args.question_id:
        selected = [q for q in all_questions if q.id == args.question_id]
        if not selected:
            print(f"Erro: Pergunta com ID '{args.question_id}' não encontrada.", file=sys.stderr)
            return 1
    elif args.pilot:
        selected = [q for q in all_questions if q.group == "ajuste"]
        print(f"Executando PILOTO de ajuste: {len(selected)} perguntas.")
    elif args.final:
        selected = [q for q in all_questions if q.group == "avaliacao_final"]
        print(f"Executando AVALIAÇÃO FINAL: {len(selected)} perguntas.")
    elif args.all:
        selected = all_questions
        print(f"Executando CONJUNTO COMPLETO: {len(selected)} perguntas.")
    else:
        # Default para pilot
        selected = [q for q in all_questions if q.group == "ajuste"]
        print(f"Nenhum filtro especificado. Executando piloto padrão ({len(selected)} perguntas).")

    records: list[ComparisonRecord] = []
    exp_id = f"exp_{int(time.time())}_{uuid.uuid4().hex[:6]}"

    async with httpx.AsyncClient() as client:
        for idx, q in enumerate(selected, 1):
            print(f"\n[{idx}/{len(selected)}] Processando {q.id} ({q.type})...")
            print(f"Pergunta: {q.question}")

            # Alterna ordem entre A->B e B->A para mitigar viés de aquecimento
            order = "ba" if idx % 2 == 0 else "ab"
            rec = await run_single_comparison(q, settings, client, mock=args.mock, order=order,
                                              rag_policy=args.rag_policy)
            records.append(rec)

            print(f"  Modo A (Sem RAG): {rec.mode_a_no_rag.status} | {rec.mode_a_no_rag.total_elapsed_ms}ms")
            print(f"  Modo B (Com RAG): {rec.mode_b_rag.status} | {rec.mode_b_rag.total_elapsed_ms}ms | Hit@K: {rec.diff_summary.get('hit_at_k')}")

            if args.delay > 0 and idx < len(selected):
                await asyncio.sleep(args.delay)

    summary = summarize_records(records)

    report = ExperimentReport(
        experiment_id=exp_id,
        created_at=experiment_timestamp(),
        configuration={
            "model": settings.ollama_model,
            "embedding_model": settings.ollama_embedding_model,
            "retrieval_match_count": settings.retrieval_match_count,
            "retrieval_min_similarity": settings.retrieval_min_similarity,
            "catalog_table": settings.catalog_table,
            "mock": args.mock,
            "rag_policy": args.rag_policy,
            "grounding_version": GROUNDING_VERSION,
            "ollama_num_ctx": settings.ollama_num_ctx,
        },
        summary=summary,
        records=records,
    )

    write_report(report, output_dir)

    if args.export_csv:
        csv_path = Path(args.csv_file)
        write_csv_rows(records, csv_path)
        print(f"[OK] Linhas exportadas para a Planilha Mestra: {csv_path}")

    print("\nResumo da Execução:")
    print(f"  Perguntas avaliadas: {summary['total_questions']}")
    print(f"  Mediana Latência Sem RAG: {summary['median_latency_a_ms']} ms")
    print(f"  Mediana Latência Com RAG: {summary['median_latency_b_ms']} ms")
    if summary["hit_at_k_total"]:
        print(f"  Hit@K Recuperação: {summary['hit_at_k_percentage']}% ({summary['hit_at_k_hits']}/{summary['hit_at_k_total']})")

    return 0


def summarize_records(records: list[ComparisonRecord]) -> dict[str, Any]:
    latencies_a = [r.mode_a_no_rag.total_elapsed_ms for r in records if r.mode_a_no_rag.status == "ok"]
    latencies_b = [r.mode_b_rag.total_elapsed_ms for r in records if r.mode_b_rag.status == "ok"]
    hits = [r.mode_b_rag.retrieval.hit_at_k for r in records if r.mode_b_rag.retrieval and r.mode_b_rag.retrieval.hit_at_k is not None]
    r1_a = [r.diff_summary.get("rouge1_a", 0.0) for r in records]
    r1_b = [r.diff_summary.get("rouge1_b", 0.0) for r in records]
    cos_a = [r.diff_summary.get("cosine_a", 0.0) for r in records]
    cos_b = [r.diff_summary.get("cosine_b", 0.0) for r in records]

    summary = {
        "total_questions": len(records),
        "mode_a_success": sum(1 for r in records if r.mode_a_no_rag.status == "ok"),
        "mode_a_errors": sum(1 for r in records if r.mode_a_no_rag.status == "error"),
        "mode_b_success": sum(1 for r in records if r.mode_b_rag.status == "ok"),
        "mode_b_errors": sum(1 for r in records if r.mode_b_rag.status == "error"),
        "mode_b_catalog_answers": sum(1 for r in records if (r.mode_b_rag.grounding or {}).get("action") == "catalog_fields"),
        "median_latency_a_ms": round(statistics.median(latencies_a), 2) if latencies_a else 0,
        "mean_latency_a_ms": round(statistics.mean(latencies_a), 2) if latencies_a else 0,
        "median_latency_b_ms": round(statistics.median(latencies_b), 2) if latencies_b else 0,
        "mean_latency_b_ms": round(statistics.mean(latencies_b), 2) if latencies_b else 0,
        "mean_rouge1_a": round(statistics.mean(r1_a), 4) if r1_a else 0.0,
        "mean_rouge1_b": round(statistics.mean(r1_b), 4) if r1_b else 0.0,
        "mean_cosine_a": round(statistics.mean(cos_a), 4) if cos_a else 0.0,
        "mean_cosine_b": round(statistics.mean(cos_b), 4) if cos_b else 0.0,
        "hit_at_k_hits": sum(1 for h in hits if h is True),
        "hit_at_k_total": len(hits),
        "hit_at_k_percentage": round((sum(1 for h in hits if h is True) / len(hits) * 100), 2) if hits else 0,
    }
    raw_records = [r for r in records if r.mode_b_rag.raw_response_text is not None]
    if raw_records:
        summary.update(
            mean_rouge1_b_raw=round(statistics.mean(r.diff_summary["rouge1_b_raw"] for r in raw_records), 4),
            mean_cosine_b_raw=round(statistics.mean(r.diff_summary["cosine_b_raw"] for r in raw_records), 4),
        )

    return summary


def write_report(report: ExperimentReport, output_dir: Path) -> Path:
    json_path = output_dir / f"experimento_{report.experiment_id}.json"
    json_path.write_text(json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[OK] Registro JSON salvo em: {json_path}")

    md_path = output_dir / f"relatorio_{report.experiment_id}.md"
    md_path.write_text(generate_markdown_report(report), encoding="utf-8")
    print(f"[OK] Relatório Markdown salvo em: {md_path}")

    return json_path


def main():
    parser = argparse.ArgumentParser(description="Executa o experimento comparativo LLM sem RAG × LLM com RAG.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--pilot", "--ajuste", action="store_true", help="Executa as 10 perguntas do piloto de ajuste.")
    group.add_argument("--final", action="store_true", help="Executa as 20 perguntas da avaliação final.")
    group.add_argument("--all", action="store_true", help="Executa todas as 30 perguntas.")
    group.add_argument("--question-id", type=str, help="Executa uma pergunta específica pelo ID (ex: FIN-01).")

    parser.add_argument("--questions-file", type=Path, default=DEFAULT_QUESTIONS_FILE, help="Caminho do arquivo JSON de perguntas.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="Diretório onde salvar os relatórios.")
    parser.add_argument("--csv-file", type=Path, default=DEFAULT_PLANILHA_CSV, help="Caminho da Planilha Mestra CSV.")
    parser.add_argument("--export-csv", action="store_true", default=True, help="Exporta os resultados para a Planilha Mestra CSV.")
    parser.add_argument("--no-export-csv", dest="export_csv", action="store_false", help="Não exporta para CSV.")
    parser.add_argument("--mock", action="store_true", help="Executa em modo simulado/mock (sem depender de Ollama online).")
    parser.add_argument("--k", type=int, help="Número de documentos recuperados (top K).")
    parser.add_argument("--threshold", type=float, help="Similaridade mínima para recuperação.")
    parser.add_argument("--model", type=str, help="Substitui temporariamente o modelo Ollama nesta execução (ex: qwen2.5:3b).")
    parser.add_argument("--rag-policy", choices=RAG_POLICIES, default="validated",
                        help="legacy: contexto original; selected: seleciona local; validated: seleciona e usa campos do catálogo (padrão).")
    parser.add_argument("--delay", type=float, default=0.5, help="Tempo de espera em segundos entre requisições.")

    args = parser.parse_args()
    return asyncio.run(main_async(args))


if __name__ == "__main__":
    sys.exit(main())
