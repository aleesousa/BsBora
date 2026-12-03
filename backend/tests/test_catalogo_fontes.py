"""Semana 6 (#70): carregadores informam de onde veio cada parte do catálogo.

Os carregadores de events_adapter.py têm fallback para arquivos locais. Com o
parâmetro opcional `fontes`, eles passam a dizer se cada parte veio do Supabase,
do arquivo local ou se falhou; o Planejador usa isso no log planner_catalogo.
"""

from dataclasses import replace
import json
import logging

import httpx
import pytest

from backend.agents.planner.agents import AgentGateway
from backend.agents.planner.llm import PlannerLLM
from backend.agents.planner.orchestrator import AVISO_CATALOGO_PARCIAL, Planner
from backend.agents.planner.sessions import SessionStore
from backend.catalog import load_catalog
from backend.events_adapter import load_events, load_reconciliation_catalog
from backend.tests.test_events_integration import EVENT, SETTINGS
from backend.tests.test_planner_observabilidade_cartaz import EVENTOS_REAL, eventos, um
from backend.tests.test_search_documents import ROW as PASSEIO

TABELAS = ("passeios", "sessoes_cinema", "eventos_brasilia")


def recusa(request):
    raise httpx.ConnectError("conexão recusada", request=request)


@pytest.fixture
def snapshot_de_eventos(monkeypatch, tmp_path):
    """Arquivo local de eventos no lugar do real, para o teste não depender dos dados do repositório."""
    monkeypatch.setattr("backend.events_adapter.ROOT", tmp_path)
    arquivo = tmp_path / "dados/scraper/eventos_consolidados_brasilia.json"
    arquivo.parent.mkdir(parents=True)
    arquivo.write_text(json.dumps([EVENT]))
    return arquivo


@pytest.mark.anyio
async def test_eventos_do_supabase():
    settings = replace(SETTINGS, catalog_table="eventos_brasilia")
    fontes = {}
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=[EVENT]))) as c:
        tours = await load_events(settings, c, fontes=fontes)
    assert tours and fontes == {"eventos": "supabase"}


@pytest.mark.anyio
@pytest.mark.parametrize("resposta", [lambda r: httpx.Response(503), recusa])
async def test_eventos_do_arquivo_local_depois_de_falha_do_supabase(snapshot_de_eventos, resposta):
    settings = replace(SETTINGS, catalog_table="eventos_brasilia")
    fontes = {}
    async with httpx.AsyncClient(transport=httpx.MockTransport(resposta)) as c:
        tours = await load_events(settings, c, fontes=fontes)
    assert tours and fontes == {"eventos": "arquivo_local_apos_falha"}


@pytest.mark.anyio
async def test_eventos_do_arquivo_local_quando_a_tabela_nao_esta_habilitada(snapshot_de_eventos):
    # Configuração atual da equipe sem eventos_brasilia: o Supabase nem é consultado para eventos.
    settings = replace(SETTINGS, catalog_table="passeios")
    fontes = {}
    async with httpx.AsyncClient(transport=httpx.MockTransport(recusa)) as c:
        tours = await load_events(settings, c, fontes=fontes)
    assert tours and fontes == {"eventos": "arquivo_local"}


@pytest.mark.anyio
async def test_sem_supabase_e_sem_arquivo_os_eventos_falham(monkeypatch, tmp_path):
    monkeypatch.setattr("backend.events_adapter.ROOT", tmp_path)
    settings = replace(SETTINGS, catalog_table="eventos_brasilia")
    fontes = {}
    async with httpx.AsyncClient(transport=httpx.MockTransport(recusa)) as c:
        assert await load_events(settings, c, fontes=fontes) == []
    assert fontes == {"eventos": "falhou"}


@pytest.mark.anyio
async def test_sem_o_parametro_o_carregador_funciona_como_antes(snapshot_de_eventos):
    settings = replace(SETTINGS, catalog_table="eventos_brasilia")
    async with httpx.AsyncClient(transport=httpx.MockTransport(recusa)) as c:
        assert await load_events(settings, c)


@pytest.mark.anyio
@pytest.mark.parametrize(("coordenadas", "esperado"), [
    ({"latitude": -15.7905, "longitude": -47.893}, (-15.7905, -47.893)),
    ({"latitude": "-15.7905", "longitude": "-47.893"}, (-15.7905, -47.893)),
    ({}, (None, None)),
    ({"latitude": -15.7905, "longitude": None}, (None, None)),
    ({"latitude": None, "longitude": -47.893}, (None, None)),
    ({"latitude": -23.55, "longitude": -47.893}, (None, None)),
    ({"latitude": -15.7905, "longitude": -43.17}, (None, None)),
    ({"latitude": -16.1, "longitude": -47.893}, (None, None)),
    ({"latitude": -15.7905, "longitude": -47.3}, (None, None)),
    ({"latitude": "inválida", "longitude": -47.893}, (None, None)),
    ({"latitude": -15.7905, "longitude": "NaN"}, (None, None)),
])
async def test_catalogo_de_passeios_mantem_apenas_pares_validos(coordenadas, esperado):
    def responder(request):
        assert request.url.path == "/rest/v1/passeios"
        assert request.url.params["select"] == "*"
        assert request.url.params["publicado"] == "eq.true"
        return httpx.Response(200, json=[
            {**PASSEIO, **coordenadas},
            {**PASSEIO, "codigo": "BSB-002", "publicado": False},
        ])

    settings = replace(SETTINGS, catalog_table="passeios")
    async with httpx.AsyncClient(transport=httpx.MockTransport(responder)) as client:
        passeio, = await load_catalog(settings, client)

    assert passeio.codigo == PASSEIO["codigo"]
    assert (passeio.latitude, passeio.longitude) == esperado


@pytest.mark.anyio
async def test_passeio_publicado_chega_com_coordenadas_ao_catalogo_do_planejador(monkeypatch, tmp_path):
    monkeypatch.setattr("backend.events_adapter.ROOT", tmp_path)

    def responder(request):
        assert request.url.path == "/rest/v1/passeios"
        if request.url.params["offset"] == "0":
            return httpx.Response(200, json=[{**PASSEIO, "latitude": -15.7905, "longitude": -47.893}])
        assert request.url.params["offset"] == "1"
        return httpx.Response(200, json=[])

    settings = replace(SETTINGS, catalog_table="passeios")
    async with httpx.AsyncClient(transport=httpx.MockTransport(responder)) as client:
        planner = Planner(AgentGateway(EVENTOS_REAL, client, settings), PlannerLLM(EVENTOS_REAL), SessionStore())
        passeio, = await planner._catalogo_conciliacao(EVENT["data_inicio"])

    assert passeio.codigo == PASSEIO["codigo"]
    assert (passeio.latitude, passeio.longitude) == (-15.7905, -47.893)


@pytest.mark.anyio
async def test_catalogo_de_conciliacao_informa_cada_parte_quando_o_supabase_cai(snapshot_de_eventos):
    settings = replace(SETTINGS, catalog_tables=TABELAS)
    fontes = {}
    async with httpx.AsyncClient(transport=httpx.MockTransport(recusa)) as c:
        catalogo = await load_reconciliation_catalog(settings, c, fontes=fontes)
    assert catalogo  # os eventos do arquivo local continuam disponíveis
    assert fontes["eventos"] == "arquivo_local_apos_falha"
    assert fontes["passeios"] == "falhou"
    # Sem arquivo local de cinema neste teste: a parte fica sem sessões.
    assert fontes["cinema"] in ("falhou", "vazio")


@pytest.mark.anyio
async def test_planejador_registra_catalogo_parcial_quando_o_supabase_cai(snapshot_de_eventos, caplog):
    """Reproduz o cenário 06 da evidência: Supabase fora do ar com o fallback local dos carregadores."""
    settings = replace(SETTINGS, catalog_tables=TABELAS)
    async with httpx.AsyncClient(transport=httpx.MockTransport(recusa)) as c:
        planner = Planner(AgentGateway(EVENTOS_REAL, c, settings), PlannerLLM(EVENTOS_REAL), SessionStore())
        with caplog.at_level(logging.INFO, logger="uvicorn.error"):
            catalogo = await planner._catalogo_conciliacao(EVENT["data_inicio"])

    assert catalogo and planner.catalogo_origem == "parcial"
    assert planner.avisos_do_catalogo() == [AVISO_CATALOGO_PARCIAL]
    registro = um(eventos(caplog), "planner_catalogo")
    assert registro["origem"] == "parcial" and registro["falhas"] == []
    assert registro["fontes"]["eventos"] == "arquivo_local_apos_falha"
    assert registro["fontes"]["passeios"] == "falhou"
