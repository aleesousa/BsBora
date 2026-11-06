import asyncio
import json

import httpx
import pytest

from backend import demo_rag
from backend.assistant import ReplyTrace, reply
from backend.contracts import ChatRequest
from backend.demo_rag import demonstrate, render_report, source_link, write_report
from backend.tests.test_assistant import BODY, SETTINGS, TOUR, retrieval_payload
from backend.report_pdf import PdfGenerationError


def run_demo(*, tours=None, no_match=False, search_status=200, model_status=200):
    retrieval_calls, model_calls = [], []
    payload = retrieval_payload(tours if tours is not None else [TOUR])
    if no_match:
        payload["matches"] = []

    def handle(request):
        if request.url.host == "example.supabase.co":
            assert request.url.path == "/rest/v1/rpc/buscar_passeios"
            retrieval_calls.append(request)
            return httpx.Response(search_status, json=payload)
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "embeddinggemma:300m", "digest": "a" * 64}]})
        if request.url.path == "/api/embed":
            return httpx.Response(200, json={"embeddings": [[1.0] + [0.0] * 767]})
        assert request.url.path == "/api/chat"
        model_calls.append(json.loads(request.content))
        return httpx.Response(model_status, json={
            "done": True, "done_reason": "stop",
            "message": {"content": json.dumps({"message": "É um museu de arte.", "itinerary": []})},
        })

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            return await demonstrate(ChatRequest.model_validate(BODY), SETTINGS, client)

    return asyncio.run(run()), retrieval_calls, model_calls


def test_relatorio_usa_a_busca_da_propria_geracao_e_os_campos_realmente_enviados():
    long_tour = {**TOUR, "descricao": "Museu de arte. " * 100}
    record, searches, calls = run_demo(tours=[long_tour])
    assert len(searches) == len(calls) == 1
    context = json.loads(calls[0]["messages"][0]["content"].rsplit("\n", 1)[1])
    assert record["trace"]["model_catalog"] == context["catalogo"]
    assert record["trace"]["retrieval"]["matches"][0]["metadata"]["descricao"] == long_tour["descricao"].strip()
    assert context["catalogo"][0]["descricao"].endswith(" [texto abreviado]")
    assert record["trace"]["model_called"] is True
    assert record["trace"]["model_elapsed_ms"] >= 0
    assert record["response"]["message"] == "É um museu de arte."
    assert record["error"] is None
    assert SETTINGS.supabase_publishable_key not in json.dumps(record)
    assert "supabase_url" not in json.dumps(record)
    html = render_report(record)
    assert TOUR["fonte_url"] in html
    assert 'href="#doc-1"' in html


def test_sem_correspondencia_registra_abstencao_sem_fontes_falsamente_enviadas():
    record, searches, calls = run_demo(no_match=True)
    assert len(searches) == 1 and not calls
    assert record["trace"]["retrieval"]["status"] == "no_match"
    assert record["trace"]["model_catalog"] == []
    assert record["trace"]["model_called"] is False
    assert record["trace"]["model_elapsed_ms"] is None
    assert "evidência suficiente" in record["response"]["message"]
    assert "Nenhuma fonte foi enviada" in render_report(record)


def test_erro_de_infraestrutura_nao_parece_abstencao_ou_sucesso():
    record, searches, calls = run_demo(search_status=500)
    assert len(searches) == 1 and not calls
    assert record["response"] is None
    assert record["error"]["status"] == 503
    assert record["trace"]["retrieval"] is None
    assert "Falha registrada" in render_report(record)


def test_falha_do_modelo_preserva_documentos_e_nao_inventa_resposta():
    record, searches, calls = run_demo(model_status=500)
    assert len(searches) == len(calls) == 1
    assert record["response"] is None
    assert record["error"]["status"] == 503
    assert record["trace"]["retrieval"]["matches"][0]["codigo"] == TOUR["codigo"]
    assert record["trace"]["model_elapsed_ms"] >= 0


def test_trace_reutilizado_nao_vaza_documentos_de_outra_pergunta():
    trace = ReplyTrace(model_catalog=[TOUR], model_called=True, model_elapsed_ms=123)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: None)) as client:
            return await reply(ChatRequest.model_validate({**BODY, "message": "Olá"}), SETTINGS, client, trace=trace)

    response = asyncio.run(run())
    assert response.message
    assert trace.retrieval is None
    assert trace.model_catalog == []
    assert trace.model_called is False
    assert trace.model_elapsed_ms is None


def test_relatorios_preservam_rodadas_e_escapam_conteudo_do_catalogo(tmp_path):
    record, _, _ = run_demo(tours=[{**TOUR, "nome": '<script>alert("catálogo")</script>'}])
    record["request"]["message"] = '<img src=x onerror="alert(1)">'
    first = write_report(record, tmp_path)
    second = write_report(record, tmp_path)
    assert first != second and first.exists() and second.exists()
    assert json.loads((first.parent / "registro.json").read_text(encoding="utf-8")) == record
    html = first.read_text(encoding="utf-8")
    assert "<script>" not in html and "<img src=x" not in html
    assert "&lt;script&gt;" in html
    assert '<a href="javascript:' not in source_link('javascript:alert("fonte")')


@pytest.mark.parametrize("pdf_fails,system_fails", [(False, False), (True, False), (False, True)])
def test_comando_gera_pdf_da_mesma_execucao_e_sinaliza_falhas(tmp_path, monkeypatch, capsys, pdf_fails, system_fails):
    record, _, _ = run_demo(search_status=500 if system_fails else 200)
    monkeypatch.setattr(demo_rag.Settings, "from_env", lambda: SETTINGS)

    async def demonstrate(request, settings, client):
        return record

    converted = []

    def convert(report, browser):
        assert json.loads((report.parent / "registro.json").read_text(encoding="utf-8")) == record
        assert report.exists()
        converted.append(report)
        if pdf_fails:
            raise PdfGenerationError("Navegador indisponível")
        output = report.with_suffix(".pdf")
        output.write_bytes(b"%PDF-1.7")
        return output

    def unexpected_open(*args):
        pytest.fail("--no-open não deve abrir o navegador visível")

    monkeypatch.setattr(demo_rag, "demonstrate", demonstrate)
    monkeypatch.setattr(demo_rag, "create_report_pdf", convert)
    monkeypatch.setattr(demo_rag.webbrowser, "open", unexpected_open)
    code = demo_rag.main(["Qual é o passeio?", "--no-open", "--output-dir", str(tmp_path)])
    assert code == (1 if pdf_fails or system_fails else 0)
    assert len(converted) == 1
    captured = capsys.readouterr()
    if pdf_fails:
        assert "HTML e o JSON foram preservados" in captured.err
    else:
        assert "PDF:" in captured.out
        assert converted[0].with_suffix(".pdf").exists()
