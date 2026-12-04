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
from backend.assistant import reply
from backend.config import Settings
from backend.contracts import ChatRequest, EventTour, SearchRequest, today_local
from backend.events_adapter import load_events
from backend.retrieval import search
from backend.tests.test_assistant import TOUR, retrieval_payload

DAY = today_local() + timedelta(days=2)
SETTINGS = Settings(supabase_url="https://example.supabase.co", supabase_publishable_key="sb_publishable_test",
                    catalog_table="eventos_sympla", event_ranking="text", auto_index_enabled=False)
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
@pytest.mark.parametrize("mode", ["text", "hybrid"])
async def test_chat_eventos_aplica_filtros_antes_de_classificar(mode):
    settings = replace(SETTINGS, catalog_tables=("passeios", "sessoes_cinema", "eventos_brasilia"),
                       event_ranking=mode, ollama_embedding_dimensions=2)
    valid = {**EVENT, "nome_evento": "Festival de Teatro de Bonecos", "regiao_administrativa": "Guará",
             "hora_inicio": "14:30:00", "preco_minimo": 20}
    rows = [valid, {**valid, "id_evento": "WORD", "nome_evento": "Fantoches da praça"}]
    for key, value in [("hora_inicio", None), ("hora_inicio", "17:00:00"), ("regiao_administrativa", "Gama"),
                       ("regiao_administrativa", None), ("preco_minimo", 20.01), ("preco_minimo", None),
                       ("data_inicio", (DAY + timedelta(days=1)).isoformat()), ("publicado", False)]:
        rows.append({**valid, "id_evento": f"BAD-{len(rows)}", "nome_evento": f"Fantoches inválidos {len(rows)}", key: value})

    def handle(request):
        if request.url.path == "/rest/v1/eventos_brasilia":
            return httpx.Response(200, json=rows)
        assert mode == "hybrid"
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "embeddinggemma:300m", "digest": "b" * 64}]})
        assert request.url.path == "/api/embed"
        inputs = json.loads(request.content)["input"]
        assert not any("inválidos" in item for item in inputs)
        return httpx.Response(200, json={"embeddings": [[1, 0] if "Fantoches da praça" not in item else [0, 1]
                                                       for item in inputs]})

    query = f"Quais eventos de fantoches no Guará em {DAY:%d/%m/%Y} entre 14h e 16h por até R$ 20,00?"
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        result = await search(SearchRequest(message=query), settings, client)
    assert result.event_ranking == mode
    assert [match.codigo for match in result.matches] == (
        ["EVT-WORD"] if mode == "text" else ["EVT-REVIEW-33", "EVT-WORD"])
    if mode == "hybrid":
        assert result.matches[0].text_score == 0
        assert result.matches[0].similarity == 1
    assert all(EventTour.model_validate(match.metadata).regiao_administrativa == "Guará" for match in result.matches)


@pytest.mark.anyio
async def test_busca_hibrida_indisponivel_retorna_resultado_textual_com_filtro():
    settings = replace(SETTINGS, event_ranking="hybrid")

    def handle(request):
        if request.url.path == "/api/tags":
            return httpx.Response(503)
        assert request.url.path == "/rest/v1/eventos_sympla"
        return httpx.Response(200, json=[EVENT, {**EVENT, "id_evento": "WRONG-DAY", "data_inicio": (DAY + timedelta(days=1)).isoformat()}])

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        result = await search(SearchRequest(message=f"Torneio de Tabuleiro em {DAY.isoformat()}"), settings, client)
    assert result.event_ranking == "text_fallback"
    assert [match.codigo for match in result.matches] == ["EVT-REVIEW-33"]
    assert result.matches[0].similarity is None


@pytest.mark.anyio
async def test_consulta_de_eventos_entrega_sugestoes_quando_modelo_gera_roteiro_espurio():
    def handle(request):
        if request.url.path == "/rest/v1/eventos_sympla":
            return httpx.Response(200, json=[{**EVENT, "hora_inicio": "14:30:00"}])
        assert request.url.path == "/api/chat"
        draft = {"message": "Preparei um roteiro.", "itinerary": [
            {"codigo": "EVT-REVIEW-33", "date": DAY.isoformat(), "period": "tarde", "motivo": "Torneio"}]}
        return httpx.Response(200, json={"done": True, "message": {"content": json.dumps(draft)}})

    query = ChatRequest(message=f"Quais eventos de tabuleiro em {DAY.isoformat()} às 14h30?",
                        catalog_source="supabase", catalog_table="eventos_sympla", agent_planning=True,
                        context={"month": DAY.strftime("%Y-%m"), "participants": 1,
                                 "available_centavos": 5000, "origin": "Plano Piloto"})
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        result = await reply(query, SETTINGS, client)
    assert not result.itinerary
    assert not result.schedule_requested
    assert [reference.codigo for reference in result.place_references] == ["EVT-REVIEW-33"]
    assert result.place_references[0].horarios.endswith("14:30")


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


@pytest.mark.anyio
async def test_search_locais_osm_no_chat_e_retrieve():
    osm_row = {
        "id_evento": "OSM-node-555",
        "fonte": "osm_overpass",
        "nome_evento": "Café Especial Asa Norte",
        "categoria": "Gastronomia, Lazer e Feiras",
        "regiao_administrativa": "Plano Piloto",
        "endereco": "CLN 205, Asa Norte",
        "latitude": -15.76,
        "longitude": -47.88,
        "gratuito": False,
        "preco_minimo": None,
        "url_evento": "https://www.openstreetmap.org/node/555",
        "publicado": True,
        "coletado_em": "2026-12-04T10:00:00-03:00",
    }
    settings = replace(SETTINGS, catalog_table="locais_osm")

    def handle(request):
        assert request.url.path == "/rest/v1/locais_osm"
        return httpx.Response(200, json=[osm_row])

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        result = await search(SearchRequest(message="Quero um café especial na Asa Norte"), settings, client)
    assert result.matches
    assert result.matches[0].catalog_table == "locais_osm"
    assert result.matches[0].codigo == "EVT-OSM-node-555"


@pytest.mark.anyio
async def test_paginar_tabela_supabase_centralizado():
    from backend.supabase_client import paginar_tabela_supabase

    p1 = [{"id": 1}, {"id": 2}]
    p2 = [{"id": 3}]

    def handle(request):
        offset = int(request.url.params.get("offset", "0"))
        return httpx.Response(200, json=p1 if offset == 0 else p2)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        rows = await paginar_tabela_supabase(
            client,
            supabase_url="https://exemplo.supabase.co",
            supabase_key="sb_publishable_teste",
            tabela="locais_osm",
            params={"select": "id", "order": "id.asc"},
            page_size=2,
        )
    assert [r["id"] for r in rows] == [1, 2, 3]


@pytest.mark.anyio
async def test_load_events_preserva_coordenadas_df_e_descarta_invalidas(monkeypatch, tmp_path):
    from backend.events_adapter import load_reconciliation_catalog

    evs = [
        {**EVENT, "id_evento": "CUL-teatro-sesc-garagem-913-sul", "latitude": -15.8211, "longitude": -47.9212},
        {**EVENT, "id_evento": "FORA-DF", "latitude": -23.5505, "longitude": -46.6333},
        {**EVENT, "id_evento": "INCOMPLETO", "latitude": -15.79, "longitude": None},
    ]

    # 1. Via Supabase mockado
    settings = replace(SETTINGS, catalog_table="eventos_brasilia")
    def handle(_request):
        return httpx.Response(200, json=evs)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        tours_supa = await load_events(settings, client)
    por_cod = {t.codigo: t for t in tours_supa}
    assert por_cod["EVT-CUL-teatro-sesc-garagem-913-sul"].latitude == -15.8211
    assert por_cod["EVT-CUL-teatro-sesc-garagem-913-sul"].longitude == -47.9212
    assert por_cod["EVT-FORA-DF"].latitude is None and por_cod["EVT-FORA-DF"].longitude is None
    assert por_cod["EVT-INCOMPLETO"].latitude is None and por_cod["EVT-INCOMPLETO"].longitude is None

    # 2. Via arquivo local + load_reconciliation_catalog
    monkeypatch.setattr("backend.events_adapter.ROOT", tmp_path)
    snapshot = tmp_path / "dados/scraper/eventos_consolidados_brasilia.json"
    snapshot.parent.mkdir(parents=True)
    snapshot.write_text(json.dumps(evs))
    cat = await load_reconciliation_catalog(settings, client=None, include_cinema=False, include_catalog=False)
    garagem = next(c for c in cat if c.codigo == "EVT-CUL-teatro-sesc-garagem-913-sul")
    assert garagem.latitude == -15.8211 and garagem.longitude == -47.9212


@pytest.mark.anyio
async def test_load_cinema_reconciliation_preserva_coordenadas_df(monkeypatch, tmp_path):
    from datetime import date
    from backend.events_adapter import load_cinema_reconciliation

    hoje = date.today().isoformat()
    sessoes = [
        {
            "id": "00000000-0000-0000-0000-000000000001",
            "cinema_nome": "Cinemark Pier 21",
            "cinema_endereco": "Setor de Clubes Esportivos Sul, Trecho 2",
            "filme": "Filme DF",
            "data": hoje,
            "horario": "20:00:00",
            "preco_inteira": 40.0,
            "publicado": True,
            "coletado_em": f"{hoje}T10:00:00-03:00",
        },
        {
            "id": "00000000-0000-0000-0000-000000000002",
            "cinema_nome": "Cinema Desconhecido",
            "cinema_endereco": "Sem endereço",
            "filme": "Filme Sem Coord",
            "data": hoje,
            "horario": "21:00:00",
            "preco_inteira": 30.0,
            "publicado": True,
            "coletado_em": f"{hoje}T10:00:00-03:00",
        },
    ]

    # 1. Via Supabase mockado
    settings = replace(SETTINGS, catalog_table="sessoes_cinema")
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=sessoes if "offset=0" in str(r.url) else []))
    ) as client:
        supa_tours = await load_cinema_reconciliation(settings, client)
    assert supa_tours[0].latitude is not None and supa_tours[0].longitude is not None
    assert supa_tours[1].latitude is None and supa_tours[1].longitude is None

    # 2. Via snapshot local sessoes_brasilia.json
    monkeypatch.setattr("backend.events_adapter.ROOT", tmp_path)
    snap = tmp_path / "dados/scraper/sessoes_brasilia.json"
    snap.parent.mkdir(parents=True)
    snap.write_text(json.dumps(sessoes))
    local_tours = await load_cinema_reconciliation(settings, client=None)
    assert local_tours[0].latitude is not None and local_tours[0].longitude is not None
    assert local_tours[1].latitude is None and local_tours[1].longitude is None


def test_rejeita_urls_inseguras_em_contratos_e_eventos():
    from backend.contracts import validar_url_http
    from backend.events_adapter import EventRecord

    rec = EventRecord.model_validate({**EVENT, "url_evento": "javascript:alert(1)", "imagem_url": "data:text/html,x"})
    assert rec.url_evento is None
    assert rec.imagem_url is None
    assert validar_url_http("javascript:alert(1)") is None
    assert validar_url_http("https://www.sympla.com.br/evento/1") == "https://www.sympla.com.br/evento/1"
