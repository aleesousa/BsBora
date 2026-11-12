"""Testes unitários para o script de comparação de experimentos (Semana 3)."""

from pathlib import Path
import json

import httpx
import pytest

from backend.config import ROOT, Settings
from backend.experiments.contracts import (
    ComparisonRecord,
    ExperimentReport,
    GroundTruth,
    ModeResult,
    QuestionItem,
    RetrievalMatchEvidence,
    RetrievalTrace,
)
from backend.experiments.run_comparison import (
    DEFAULT_QUESTIONS_FILE,
    execute_mode_a,
    execute_mode_b,
    format_rag_documents,
    generate_blind_id,
    generate_markdown_report,
    load_questions,
    run_single_comparison,
    write_csv_rows,
)
from backend.retrieval import SearchMatch, SearchResult
from backend.search_documents import build_document
from backend.tests.test_grounding import place


def test_load_questions():
    questions = load_questions(DEFAULT_QUESTIONS_FILE)
    assert len(questions) == 30

    ajuste = [q for q in questions if q.group == "ajuste"]
    final = [q for q in questions if q.group == "avaliacao_final"]
    assert len(ajuste) == 10
    assert len(final) == 20

    # Valida distribuição dos 20 casos finais conforme planejado
    tipos_final = [q.type for q in final]
    assert tipos_final.count("fatos_locais") == 6
    assert tipos_final.count("restricoes_combinadas") == 6
    assert tipos_final.count("informacao_ausente") == 4
    assert tipos_final.count("local_fora_catalogo") == 4


def test_format_rag_documents_empty():
    assert "Nenhum documento recuperado" in format_rag_documents([])


def test_format_rag_documents_with_matches():
    match = RetrievalMatchEvidence(
        codigo="PSS-011",
        title="Museu Nacional da República",
        document_id="supabase:passeios:PSS-011",
        similarity=0.85,
        catalog_table="passeios",
        fonte_url="https://exemplo.gov.br",
        supplied_text="Museu de arte na Esplanada.",
    )
    formatted = format_rag_documents([match])
    assert "PSS-011" in formatted
    assert "Museu Nacional da República" in formatted
    assert "Fonte oficial: https://exemplo.gov.br" in formatted


def test_generate_blind_id():
    id1 = generate_blind_id("rec-01", "sem_rag")
    id2 = generate_blind_id("rec-01", "com_rag")
    id3 = generate_blind_id("rec-01", "sem_rag")
    assert len(id1) == 12
    assert id1 != id2
    assert id1 == id3


@pytest.mark.anyio
async def test_execute_mode_a_mock():
    q = QuestionItem(
        id="FIN-01",
        group="avaliacao_final",
        type="fatos_locais",
        question="Qual o preço da Água Mineral?",
        ground_truth=GroundTruth(
            expected_answer="R$ 18,00",
            expected_behavior="responder_com_fatos",
            expected_tours=["PSS-009"],
        ),
    )
    settings = Settings.from_env()
    res = await execute_mode_a(q, settings, None, mock=True)
    assert res.mode == "sem_rag"
    assert res.status == "ok"
    assert len(res.response_text) > 0
    assert res.total_elapsed_ms > 0


@pytest.mark.anyio
async def test_execute_mode_b_mock():
    q = QuestionItem(
        id="FIN-01",
        group="avaliacao_final",
        type="fatos_locais",
        question="Qual o preço da Água Mineral?",
        ground_truth=GroundTruth(
            expected_answer="R$ 18,00",
            expected_behavior="responder_com_fatos",
            expected_tours=["PSS-009"],
        ),
    )
    settings = Settings.from_env()
    res = await execute_mode_b(q, settings, None, mock=True)
    assert res.mode == "com_rag"
    assert res.status == "ok"
    assert "18,00" in res.response_text
    assert res.retrieval is not None
    assert res.retrieval.hit_at_k is True
    assert len(res.retrieval.matches) == 1
    assert res.retrieval.matches[0].codigo == "PSS-009"


@pytest.mark.anyio
async def test_run_single_comparison():
    q = QuestionItem(
        id="AJU-01",
        group="ajuste",
        type="fatos_locais",
        question="Qual o valor do MAB?",
        ground_truth=GroundTruth(
            expected_answer="Entrada gratuita",
            expected_behavior="responder_com_fatos",
            expected_tours=["PSS-017"],
        ),
    )
    settings = Settings.from_env()
    record = await run_single_comparison(q, settings, None, mock=True)
    assert record.question_id == "AJU-01"
    assert record.mode_a_no_rag.status == "ok"
    assert record.mode_b_rag.status == "ok"
    assert "len_a" in record.diff_summary
    assert "len_b" in record.diff_summary


def test_write_csv_rows(tmp_path: Path):
    csv_file = tmp_path / "test_planilha.csv"
    q = QuestionItem(
        id="FIN-07",
        group="avaliacao_final",
        type="restricoes_combinadas",
        question="Passeio cultural gratuito com rampa?",
        ground_truth=GroundTruth(
            expected_answer="Museu Nacional",
            expected_behavior="responder_com_fatos",
            expected_tours=["PSS-011"],
        ),
    )
    res_a = ModeResult(
        mode="sem_rag",
        response_text="Resposta A sem fatos",
        total_elapsed_ms=500.0,
        status="ok",
    )
    res_b = ModeResult(
        mode="com_rag",
        response_text="Resposta B com fatos",
        total_elapsed_ms=620.0,
        status="ok",
        retrieval=RetrievalTrace(
            query="q",
            effective_query="q",
            status="ok",
            model="embeddinggemma",
            model_digest="digest",
            elapsed_ms=100.0,
            match_count=3,
            min_similarity=0.3,
            hit_at_k=True,
        ),
    )
    record = ComparisonRecord(
        record_id="rec-test",
        question_id="FIN-07",
        question=q,
        mode_a_no_rag=res_a,
        mode_b_rag=res_b,
        executed_at="2026-11-10T10:00:00-03:00",
    )
    write_csv_rows([record], csv_file)

    content = csv_file.read_text(encoding="utf-8")
    lines = content.strip().splitlines()
    assert len(lines) == 3  # Header + linha A + linha B
    assert "sem_rag" in lines[1]
    assert "com_rag" in lines[2]
    assert "FIN-07" in lines[1]


def test_generate_markdown_report():
    q = QuestionItem(
        id="FIN-01",
        group="avaliacao_final",
        type="fatos_locais",
        question="Qual o preço da Água Mineral?",
        ground_truth=GroundTruth(
            expected_answer="R$ 18,00",
            expected_behavior="responder_com_fatos",
            expected_tours=["PSS-009"],
        ),
    )
    record = ComparisonRecord(
        record_id="rec-test-md",
        question_id="FIN-01",
        question=q,
        mode_a_no_rag=ModeResult(mode="sem_rag", response_text="A", total_elapsed_ms=300.0),
        mode_b_rag=ModeResult(mode="com_rag", response_text="B", total_elapsed_ms=400.0),
        executed_at="2026-11-10T10:00:00-03:00",
    )
    report = ExperimentReport(
        experiment_id="exp_test",
        created_at="2026-11-10T10:00:00-03:00",
        configuration={"model": "qwen3:8b"},
        summary={"total_questions": 1, "median_latency_a_ms": 300.0, "median_latency_b_ms": 400.0},
        records=[record],
    )
    md = generate_markdown_report(report)
    assert "# BSBora — Relatório de Comparação" in md
    assert "FIN-01" in md
    assert "Modo A (Sem RAG)" in md
    assert "Modo B (Com RAG)" in md


@pytest.mark.anyio
@pytest.mark.parametrize("policy,expected_codes,validated", [
    ("legacy", ["OUTRO", "PSS-011"], False),
    ("selected", ["PSS-011"], False),
    ("validated", ["PSS-011"], True),
])
async def test_selecao_e_validacao_preservam_recuperacao_e_resposta_original(monkeypatch, policy, expected_codes, validated):
    settings = Settings()
    tours = [place("OUTRO", "Museu de Valores", duracao_estimada_minutos=60), place()]
    matches = [SearchMatch(**build_document(tour, settings).model_dump(), similarity=0.8) for tour in tours]
    evidence = SearchResult(status="ok", query="q", effective_query="q", catalog_table="passeios",
                            model="embeddinggemma:300m", model_digest="digest", match_count=3,
                            min_similarity=0.3, published_count=2, indexed_count=2, elapsed_ms=1, matches=matches)

    async def search(*args):
        return evidence

    monkeypatch.setattr("backend.experiments.run_comparison.search", search)
    raw = "A visita dura 1 hora. Fonte: https://inventada.example/duracao"
    calls = []

    def handle(request):
        calls.append(json.loads(request.content))
        return httpx.Response(200, json={"done": True, "message": {"content": raw}})

    # O gabarito propositalmente errado não pode orientar a seleção nem a resposta.
    question = QuestionItem(id="FIN-13", group="avaliacao_final", type="informacao_ausente",
                            question="Qual a duração da visita ao Museu Nacional da República?",
                            ground_truth=GroundTruth(expected_answer="GABARITO NÃO DEVE SER ENVIADO",
                                                     expected_behavior="reconhecer_incerteza", expected_tours=["OUTRO"]))
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        result = await execute_mode_b(question, settings, client, rag_policy=policy)
    assert result.status == "ok"
    assert len(calls) == 1
    prompt = calls[0]["messages"][0]["content"]
    assert [tour.codigo for tour in tours if tour.codigo in prompt] == expected_codes
    assert "GABARITO NÃO DEVE SER ENVIADO" not in prompt
    assert len(result.retrieval.matches) == 2
    assert result.raw_response_text == raw
    if validated:
        assert "não está informada" in result.response_text
        assert "1 hora" not in result.response_text
        assert "inventada.example" not in result.response_text
        assert result.grounding["action"] == "catalog_fields"
        assert result.grounding["response_changed"] is True
    else:
        assert result.response_text == raw


@pytest.mark.anyio
async def test_validacao_nao_mascara_resposta_incompleta_como_sucesso(monkeypatch):
    async def search(*args):
        return SearchResult(status="no_match", query="q", effective_query="q", catalog_table="passeios",
                            model="embeddinggemma:300m", model_digest="digest", match_count=3,
                            min_similarity=0.3, published_count=1, indexed_count=1, elapsed_ms=1, matches=[])

    monkeypatch.setattr("backend.experiments.run_comparison.search", search)
    question = load_questions(DEFAULT_QUESTIONS_FILE)[0]
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(
        200, json={"done": True, "done_reason": "length", "message": {"content": "Resposta interrompida"}},
    ))) as client:
        result = await execute_mode_b(question, Settings(), client)
    assert result.status == "error"
    assert "incompleta" in result.error_message

