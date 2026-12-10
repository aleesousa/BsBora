"""Contrato dos provedores de mapas, privacidade, prazos e concorrência."""

import asyncio
from collections import Counter
import json
import logging
from time import perf_counter

import httpx
import pytest

from backend.agents import transport
from backend.agents.planner import AgentGateway, PlannerSettings
from backend.agents.planner.mocks import CANDIDATOS_MOCK
from backend.agents.planner.observability import medir_fase
from backend.agents.planner.schemas import PlanRequest

GEOCODIFICADOR_TESTE = "https://geo.example/search"
ORIGEM = "QNA 12 Casa 5"
DESTINO = "Teatro Sesc Garagem"
COORD_ORIGEM = (-15.8333, -48.0567)
COORD_DESTINO = (-15.8211, -47.9178)
ROTA = {"code": "Ok", "routes": [{"distance": 18200, "duration": 1500}]}


def resposta_geocodificada():
    lat, lon = COORD_ORIGEM
    return httpx.Response(200, json=[{"lon": str(lon), "lat": str(lat)}])


async def estimar(client, **kwargs):
    return await transport.calcular_transporte(
        "carro", 2, ORIGEM, DESTINO, "2026-12-12", client=client,
        prazo=asyncio.get_running_loop().time() + 5, etapas=transport.etapas_transporte(),
        nominatim_url=GEOCODIFICADOR_TESTE, **kwargs,
    )


@pytest.mark.anyio
@pytest.mark.parametrize("coordenadas,esperada", [
    (COORD_DESTINO, True),
    (None, False),
    ((-23.5505, -46.6333), False),
    ((-15.0, -47.9), False),
    ((-15.8, -49.0), False),
    ((None, -47.9178), False),
    (("invalido", -47.9178), False),
    ((float("nan"), -47.9178), False),
    ((True, False), False),
])
async def test_coordenadas_validas_e_fallback_do_destino(coordenadas, esperada):
    geocodificacoes, rotas = [], []

    def provedor(request):
        if request.url.host == "geo.example":
            geocodificacoes.append(request.url.params["q"])
            return resposta_geocodificada()
        rotas.append(request.url.path)
        return httpx.Response(200, json=ROTA)

    async with httpx.AsyncClient(transport=httpx.MockTransport(provedor)) as client:
        resultado = await estimar(client, coord_destino=coordenadas)

    assert geocodificacoes == [f"{ORIGEM}, DF, Brasil"] + ([] if esperada else [f"{DESTINO}, DF, Brasil"])
    assert resultado["destino_origem"] == ("coordenadas" if esperada else "texto")
    assert resultado["destino_por_coordenadas"] is esperada
    assert resultado["distancia_ida_km"] == 18.2
    assert resultado["tempo_estimado_min"] == 25
    assert len(rotas) == 1
    if esperada:
        assert rotas[0].endswith(";-47.9178,-15.8211")


@pytest.mark.anyio
async def test_geocodificacao_sem_resultado_nao_vaza_endereco_nem_retenta():
    chamadas = []

    def provedor(request):
        chamadas.append(request.url.host)
        return httpx.Response(200, json=[])

    async with httpx.AsyncClient(transport=httpx.MockTransport(provedor)) as client:
        resultado = await estimar(client)
    assert chamadas == ["geo.example"]
    assert resultado == {"erro": "Endereço não encontrado."}


def pedido(coordenadas=None):
    return PlanRequest(
        mensagem="Visitar parque", origem="" if coordenadas else ORIGEM, coordenadas_origem=coordenadas,
        data="2026-12-12", orcamento_centavos=8000, meio_transporte="carro",
    )


def candidato(i):
    return CANDIDATOS_MOCK[0].model_copy(update={
        "codigo": f"destino-{i}", "regiao_administrativa": f"Região {i}",
        "latitude": -15.82 - i / 100, "longitude": -47.91,
    })


def registros(caplog):
    return [json.loads(r.message) for r in caplog.records
            if r.name == "uvicorn.error" and '"agente": "transporte"' in r.message]


@pytest.mark.anyio
async def test_origem_compartilhada_com_destinos_distintos_e_logs_privados(caplog):
    consultas = Counter()

    async def provedor(request):
        if request.url.host == "geo.example":
            consultas[request.url.params["q"]] += 1
            await asyncio.sleep(0.03)
            return resposta_geocodificada()
        consultas["osrm"] += 1
        return httpx.Response(200, json=ROTA)

    settings = PlannerSettings(agents_mode="real", nominatim_url=GEOCODIFICADOR_TESTE)
    async with httpx.AsyncClient(transport=httpx.MockTransport(provedor)) as client:
        gateway = AgentGateway(settings, client)
        with (caplog.at_level(logging.INFO, logger="uvicorn.error"),
              caplog.at_level(logging.INFO, logger="httpx"),
              medir_fase("planejar", request_id="req-teste")):
            resultados, status = await gateway.em_paralelo([gateway.transporte(pedido(), candidato(i)) for i in range(3)])

    assert all(r.situacao == "ok" for r in status)
    assert all(t.distancia_km == 18.2 and t.tempo_estimado_min == 25 for t in resultados)
    assert consultas == {f"{ORIGEM}, DF, Brasil": 1, "osrm": 3}
    eventos = registros(caplog)
    assert len(eventos) == 3 and all(e["request_id"] == "req-teste" for e in eventos)
    origens = [e["etapas"]["origem"] for e in eventos]
    assert sum(e["cache_hit"] for e in origens) == 2
    assert sum(e["tentativas"] for e in origens) == 1
    for evento in eventos:
        assert evento["total_ms"] >= evento["duracao_ms"]
        assert evento["etapas"]["destino"]["fonte"] == "coordenadas"
        assert evento["etapas"]["destino"]["tentativas"] == 0
        assert evento["etapas"]["osrm"]["tentativas"] == 1
        assert all(etapa["duracao_ms"] is not None for etapa in evento["etapas"].values())
    assert all(dado not in caplog.text for dado in (ORIGEM, "-15.82", "-47.91", str(COORD_ORIGEM[0])))


@pytest.mark.anyio
async def test_limite_publico_compartilhado_entre_gateways_inclusive_em_retentativa(monkeypatch):
    monkeypatch.setattr(transport, "_limite_publico", transport.LimiteNominatim())
    inicios = []
    consultas = Counter()

    async def provedor(request):
        if request.url.host == "nominatim.openstreetmap.org":
            inicios.append(perf_counter())
            texto = request.url.params["q"]
            consultas[texto] += 1
            if texto.startswith(ORIGEM) and consultas[texto] == 1:
                return httpx.Response(503)
            return resposta_geocodificada()
        return httpx.Response(200, json=ROTA)

    settings = PlannerSettings(agents_mode="real", agent_timeout_seconds=4)
    async with httpx.AsyncClient(transport=httpx.MockTransport(provedor)) as client:
        gateways = [AgentGateway(settings, client) for _ in range(2)]
        entradas = [pedido(), pedido().model_copy(update={"origem": "Outra região"})]
        resultados = await asyncio.gather(*(g.em_paralelo([g.transporte(p, candidato(i))])
                                            for i, (g, p) in enumerate(zip(gateways, entradas))))
    assert all(status[0].situacao == "ok" for _, status in resultados)
    assert len(inicios) == 3
    assert all(b - a >= 0.995 for a, b in zip(inicios, inicios[1:]))


class CorpoLento(httpx.AsyncByteStream):
    def __init__(self):
        self.iniciou = asyncio.Event()
        self.fechou = False

    async def __aiter__(self):
        self.iniciou.set()
        await asyncio.sleep(10)
        yield b"{}"

    async def aclose(self):
        self.fechou = True


@pytest.mark.anyio
@pytest.mark.parametrize("cancelar", [False, True])
async def test_prazo_inclui_fila_e_encerra_leitura_em_andamento(caplog, cancelar):
    corpo = CorpoLento()
    chamadas = []

    def provedor(request):
        chamadas.append(request.url.host)
        return httpx.Response(200, stream=corpo)

    settings = PlannerSettings(agents_mode="real", agent_timeout_seconds=0.12, transport_concurrency=1)
    async with httpx.AsyncClient(transport=httpx.MockTransport(provedor)) as client:
        gateway = AgentGateway(settings, client)
        with caplog.at_level(logging.INFO, logger="uvicorn.error"), medir_fase("planejar"):
            lote = [gateway.transporte(pedido(COORD_ORIGEM), candidato(i)) for i in range(2)]
            tarefa = asyncio.create_task(gateway.em_paralelo(lote))
            await asyncio.wait_for(corpo.iniciou.wait(), timeout=1)
            if cancelar:
                tarefa.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await tarefa
            else:
                valores, status = await tarefa
                assert valores == [None, None]
                assert [r.situacao for r in status] == ["timeout", "timeout"]

            assert corpo.fechou
            await asyncio.sleep(0.23)

    assert chamadas == ["router.project-osrm.org"]
    primeira, segunda = registros(caplog)
    assert primeira["etapas"]["osrm"]["tentativas"] == 1
    assert primeira["etapas"]["osrm"]["situacao"] == "cancelado"
    assert segunda["etapas"]["osrm"]["tentativas"] == 0
    assert segunda["duracao_ms"] == 0
    if not cancelar:
        assert 100 <= segunda["fila_ms"] < 220
        assert primeira["total_ms"] < 220


@pytest.mark.anyio
@pytest.mark.parametrize("status_esperado,tentativas", [(400, 1), (429, 1), (503, 3)])
async def test_retentativa_so_para_falha_transitoria(status_esperado, tentativas):
    chamadas = []

    def provedor(request):
        chamadas.append(request.url.host)
        return httpx.Response(status_esperado)

    settings = PlannerSettings(agents_mode="real", agent_timeout_seconds=1)
    async with httpx.AsyncClient(transport=httpx.MockTransport(provedor)) as client:
        gateway = AgentGateway(settings, client)
        resultados, status = await gateway.em_paralelo([gateway.transporte(pedido(COORD_ORIGEM), candidato(0))])
    assert resultados == [None] and status[0].situacao == "falhou"
    assert chamadas == ["router.project-osrm.org"] * tentativas
