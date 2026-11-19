"""Regressões da integração do PR #33 com RAG, Planejador e Financeiro."""

from dataclasses import replace
from datetime import timedelta
import json

import httpx
import pytest

from backend.agents.contracts import EventsFilter
from backend.agents.events import EventsAgent
from backend.agents.financial import FinancialAgent
from backend.agents.planner.financial_proposals import proposta_financeira
from backend.agents.planner.schemas import PlanRequest, TransportEstimate
from backend.config import Settings
from backend.contracts import SearchRequest, today_local
from backend.events_adapter import load_events
from backend.retrieval import search
from backend.tests.test_assistant import TOUR, retrieval_payload

DAY = today_local() + timedelta(days=2)
SETTINGS = Settings(supabase_url="https://example.supabase.co", supabase_publishable_key="sb_publishable_test",
                    catalog_table="eventos_sympla", auto_index_enabled=False)
EVENT = {"id_evento": "REVIEW-33", "nome_evento": "Torneio de Tabuleiro", "categoria": "Geek",
         "data_inicio": DAY.isoformat(), "data_fim": (DAY + timedelta(days=2)).isoformat(),
         "gratuito": False, "preco_minimo": 50, "publicado": True}


@pytest.mark.anyio
@pytest.mark.parametrize("preco,gratuito,valor,status", [
    (50, False, None, "dados_insuficientes"),
    (0, False, None, "dados_insuficientes"),
    (None, False, None, "dados_insuficientes"),
    (None, True, 0, "aprovado"),
])
async def test_preco_do_evento_chega_ao_financeiro_sem_inventar_teto(preco, gratuito, valor, status):
    calls = []
    def handle(request):
        calls.append(request.url.path)
        assert request.url.path == "/rest/v1/eventos_sympla"
        assert request.url.params["select"] == "*"
        return httpx.Response(200, json=[{**EVENT, "preco_minimo": preco, "gratuito": gratuito}])

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        response = await EventsAgent(SETTINGS).discover(EventsFilter(checar_clima=False), client)
    assert calls == ["/rest/v1/eventos_sympla"]  # Fonte única, sem duplicar a consulta.
    candidato = response.candidatos[0]
    assert candidato.tipo == "evento"
    pedido = PlanRequest(mensagem="Quero ir ao torneio", origem="Guará", data=DAY, orcamento_centavos=5000)
    proposta = proposta_financeira(pedido, candidato, TransportEstimate(meio="onibus", custo_trecho_centavos=0))
    assert proposta.custos[0].valor_centavos == valor
    assert FinancialAgent().evaluate(proposta).status == status


@pytest.mark.anyio
async def test_rag_misto_consulta_eventos_sem_enviar_tabelas_nao_indexadas_a_rpc():
    settings = replace(SETTINGS, catalog_table="passeios", catalog_tables=("passeios", "eventos_brasilia", "eventos_sympla"))
    rpc_tables, event_tables = [], []
    def handle(request):
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "embeddinggemma:300m", "digest": "a" * 64}]})
        if request.url.path == "/api/embed":
            return httpx.Response(200, json={"embeddings": [[1.0] + [0.0] * 767]})
        if request.url.path == "/rest/v1/rpc/buscar_passeios":
            rpc_tables.append(json.loads(request.content)["p_catalog_table"])
            return httpx.Response(200, json=retrieval_payload([TOUR]))
        assert request.url.path in ("/rest/v1/eventos_brasilia", "/rest/v1/eventos_sympla")
        event_tables.append(request.url.path)
        return httpx.Response(200, json=[EVENT])

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        result = await search(SearchRequest(message="Torneio de Tabuleiro", requested_dates=[DAY]), settings, client)
    assert rpc_tables == ["passeios"]
    assert event_tables == ["/rest/v1/eventos_brasilia", "/rest/v1/eventos_sympla"]
    assert [m.codigo for m in result.matches] == [TOUR["codigo"], "EVT-REVIEW-33"]
    event = result.matches[1]
    assert event.catalog_table == "eventos_brasilia"
    assert event.metadata["data_inicio"] == DAY.isoformat()
    assert event.metadata["preco_maximo"] is None
    assert event.similarity is None


@pytest.mark.anyio
@pytest.mark.parametrize("query,dates,count", [
    ("Torneio de Tabuleiro", [DAY + timedelta(days=1)], 1),
    ("Torneio de Tabuleiro", [DAY + timedelta(days=3)], 0),
    ("Torneio gratuito", [], 0),
    ("Quero eventos culturais", [], 1),
    ("Quero trilhas", [], 0),
])
async def test_busca_de_eventos_filtra_assunto_periodo_e_gratuidade_sem_ollama(query, dates, count):
    def handle(request):
        assert request.url.path == "/rest/v1/eventos_sympla"
        return httpx.Response(200, json=[EVENT])
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        result = await search(SearchRequest(message=query, requested_dates=dates), SETTINGS, client)
    assert len(result.matches) == count
    assert result.retrieval_method == "catalog_text"


@pytest.mark.anyio
async def test_adaptador_consulta_todas_as_fontes_ativas_preservando_origem():
    settings = replace(SETTINGS, catalog_tables=("eventos_sympla", "eventos_brasilia"))
    def handle(request):
        table = request.url.path.rsplit("/", 1)[1]
        assert table in settings.enabled_tables
        return httpx.Response(200, json=[{**EVENT, "id_evento": table}])
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        tours = await load_events(settings, client)
    assert [t.origem_tabela for t in tours] == list(settings.enabled_tables)


@pytest.mark.anyio
async def test_eventos_offline_preservam_fonte_configurada_e_preco_incerto(monkeypatch, tmp_path):
    monkeypatch.setattr("backend.events_adapter.ROOT", tmp_path)
    snapshot = tmp_path / "dados/scraper/eventos_consolidados_brasilia.json"
    snapshot.parent.mkdir(parents=True)
    snapshot.write_text(json.dumps([EVENT]))
    settings = replace(SETTINGS, catalog_table="eventos_brasilia")
    def handle(request):
        assert request.url.path == "/rest/v1/eventos_brasilia"
        return httpx.Response(503)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        result = await search(SearchRequest(message="Torneio de Tabuleiro"), settings, client)
    assert result.matches[0].catalog_table == "eventos_brasilia"
    assert result.matches[0].metadata["preco_maximo"] is None
