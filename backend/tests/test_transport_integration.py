"""Contrato real Transporte -> Planejador -> Financeiro com entradas simuladas."""

from dataclasses import replace
from datetime import datetime
import json

import httpx
import pytest

from backend.agents import transport
from backend.agents.financial import FinancialAgent
from backend.agents.planner import AgentGateway, Planner, PlannerLLM, PlannerSettings, SessionStore
from backend.agents.planner.financial_proposals import proposta_financeira
from backend.agents.planner import mocks, orchestrator
from backend.agents.planner.mocks import CANDIDATOS_MOCK
from backend.agents.planner.schemas import DetailRequest, PlanRequest
from backend.errors import AssistantError
from dados.scraper import combustivel_pbev_df

SETTINGS = PlannerSettings(agents_mode="real", mock_agents=frozenset({"rag", "eventos", "clima"}), llm_mode="fake")
BUSCAR_ROTA_REAL = transport.MapasTransporte.buscar_rota_api
GEOCODIFICADOR_TESTE = "https://geo.example/search"


def pedido(meio="carro", participantes=2, data="2026-11-19", teto=10000):
    return PlanRequest(mensagem="Visitar parque", origem="Taguatinga", data=data,
                       participantes=participantes, orcamento_centavos=teto, meio_transporte=meio)


@pytest.fixture(autouse=True)
async def mapas_simulados(monkeypatch):
    async def rota(self, client, origem, destino, *args):
        assert origem == "Taguatinga"
        return 10.0, 20

    monkeypatch.setattr(transport.MapasTransporte, "buscar_rota_api", rota)
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(500))) as client:
        yield client


@pytest.fixture(autouse=True)
def combustivel_simulado(monkeypatch):
    monkeypatch.setitem(combustivel_pbev_df.PRECO_MEDIO_ANP_DF_CENTAVOS, "gasolina", 619)
    monkeypatch.setitem(combustivel_pbev_df.TABELA_PBEV_KM_POR_LITRO["hatch_compacto"], "gasolina",
                        {"urbano": 13.2, "rodoviario": 15.4})
    monkeypatch.setitem(combustivel_pbev_df.TABELA_PBEV_KM_POR_LITRO["moto"], "gasolina",
                        {"urbano": 35.0, "rodoviario": 38.0})


@pytest.fixture
def quinta_simulada(monkeypatch):
    class RelogioSimulado(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 11, 18, 12, tzinfo=orchestrator.BRASILIA).astimezone(tz)

    monkeypatch.setattr(orchestrator, "datetime", RelogioSimulado)
    return "2026-11-19"


@pytest.mark.anyio
async def test_reuso_de_transporte_distingue_coordenadas_na_mesma_regiao(monkeypatch, mapas_simulados):
    primeira = (-15.8, -47.9)
    segunda = (-15.81, -47.91)
    distancias = {primeira: 10.0, segunda: 15.0, None: 20.0}
    consultas = []

    async def rota(self, client, origem, destino, coord_origem, coord_destino, *args):
        consultas.append(coord_destino)
        return distancias[coord_destino], 20

    monkeypatch.setattr(transport.MapasTransporte, "buscar_rota_api", rota)
    base = CANDIDATOS_MOCK[0]
    candidatos = [base.model_copy(update={"codigo": f"coord-{i}", "latitude": lat, "longitude": lon})
                  for i, (lat, lon) in enumerate([primeira, primeira, segunda, (primeira[0], None)])]
    planner = Planner(AgentGateway(SETTINGS, mapas_simulados), PlannerLLM(SETTINGS), SessionStore())
    resultados, _ = await planner._estimar_transportes(pedido(), candidatos, {})

    assert consultas == [primeira, segunda, None]
    assert [resultado.distancia_km for resultado in resultados] == [10.0, 10.0, 15.0, 20.0]


@pytest.mark.anyio
async def test_localizacao_do_navegador_e_usada_diretamente_na_rota(monkeypatch):
    coordenadas = [-15.813146, -47.929254]
    p = PlanRequest.model_validate({
        **pedido().model_dump(), "origem": "Minha localização atual", "coordenadas_origem": coordenadas,
    })
    assert "coordenadas_origem" not in p.model_dump()
    candidato = CANDIDATOS_MOCK[0].model_copy(update={"latitude": None, "longitude": None})

    def mapas(request):
        if request.url.host == "geo.example":
            assert request.url.params["q"] == f"{candidato.regiao_administrativa}, DF, Brasil"
            return httpx.Response(200, json=[{"lon": "-47.9", "lat": "-15.8"}])
        assert "-47.929254,-15.813146;-47.9,-15.8" in request.url.path
        return httpx.Response(200, json={"code": "Ok", "routes": [{"distance": 10000, "duration": 1200}]})

    monkeypatch.setattr(transport.MapasTransporte, "buscar_rota_api", BUSCAR_ROTA_REAL)
    async with httpx.AsyncClient(transport=httpx.MockTransport(mapas)) as client:
        gateway = AgentGateway(replace(SETTINGS, nominatim_url=GEOCODIFICADOR_TESTE), client)
        estimativa = await gateway._transporte_real(p, candidato)
    assert estimativa.distancia_km == 10.0
    assert estimativa.tempo_estimado_min == 20


@pytest.mark.anyio
@pytest.mark.parametrize("meio,participantes,esperado", [
    ("carro", 2, 938), ("carro", 5, 938), ("carro", 6, 1876),
    ("moto", 2, 354), ("moto", 3, 708), ("moto", 6, 1062),
    ("uber", 2, 4500), ("uber", 6, 9000),
])
async def test_total_de_ida_e_volta_entra_uma_vez_sem_converter_centavos(meio, participantes, esperado, mapas_simulados):
    p = pedido(meio, participantes, teto=esperado)
    t = await AgentGateway(SETTINGS, mapas_simulados)._transporte_real(p, CANDIDATOS_MOCK[0])
    assert t.distancia_km == 10.0
    assert t.tempo_estimado_min == 20
    assert t.custo_trecho_centavos is None
    trecho, = t.trechos
    assert trecho.sentido == "ida_e_volta"
    assert trecho.incidencia == "grupo"
    assert trecho.tipo_valor == "estimado"
    assert trecho.valor_centavos == esperado
    assert trecho.fonte
    f = FinancialAgent().evaluate(proposta_financeira(p, CANDIDATOS_MOCK[0], t))
    assert f.status == "aprovado"
    assert f.total_centavos == esperado
    assert f.saldo_restante_centavos == 0
    assert f.excedente_orcamento_centavos == 0
    custo, = [item for item in f.custos_discriminados if item.categoria == "transporte"]
    assert custo.quantidade == 1
    assert custo.subtotal_centavos == esperado
    assert custo.fonte == trecho.fonte


@pytest.mark.anyio
@pytest.mark.parametrize("meio,participantes,esperado", [
    ("carro", 2, 1300), ("carro", 6, 2600),
    ("moto", 2, 433), ("moto", 6, 1299),
])
async def test_fallback_de_combustivel_calcula_ida_e_volta_por_veiculo(monkeypatch, meio, participantes, esperado, mapas_simulados):
    def base_indisponivel(*args, **kwargs):
        raise ImportError("Base de combustível indisponível")

    monkeypatch.setattr(combustivel_pbev_df, "estimar_custo_combustivel_centavos", base_indisponivel)
    p = pedido(meio, participantes, teto=esperado)
    t = await AgentGateway(SETTINGS, mapas_simulados)._transporte_real(p, CANDIDATOS_MOCK[0])
    trecho, = t.trechos
    assert trecho.sentido == "ida_e_volta"
    assert trecho.valor_centavos == esperado


@pytest.mark.anyio
@pytest.mark.parametrize("data,participantes,esperado", [
    ("2026-11-19", 2, 2400), ("2026-11-19", 6, 7200),
    ("2026-11-22", 2, 0), ("2026-11-20", 2, 0),
])
async def test_onibus_recebe_data_iso_e_conta_ida_e_volta_uma_vez(data, participantes, esperado, mapas_simulados):
    p = pedido("onibus", participantes, data, teto=esperado)
    t = await AgentGateway(SETTINGS, mapas_simulados)._transporte_real(p, CANDIDATOS_MOCK[0])
    assert t.tempo_estimado_min == 20
    assert len(t.trechos) == 1
    trecho = t.trechos[0]
    assert trecho.sentido == "ida_e_volta"
    assert trecho.valor_centavos == esperado
    assert trecho.incidencia == "grupo"
    f = FinancialAgent().evaluate(proposta_financeira(p, CANDIDATOS_MOCK[0], t))
    assert f.status == "aprovado"
    assert f.total_centavos == esperado
    assert f.custos_discriminados[1].quantidade == 1
    assert "rotas de carro" in f.custos_discriminados[1].observacao


@pytest.mark.anyio
@pytest.mark.parametrize("valor", [-1, 13.0, "1300", True, float("inf"), float("nan")])
async def test_valor_invalido_do_transporte_nao_e_coagido_nem_aprovado(monkeypatch, valor, mapas_simulados):
    async def calcular_invalido(*args, **kwargs):
        return {"meio": "carro", "custo_total_centavos": valor}

    monkeypatch.setattr(transport, "calcular_transporte", calcular_invalido)
    gateway, p = AgentGateway(SETTINGS, mapas_simulados), pedido()
    (t,), registros = await gateway.em_paralelo([gateway.transporte(p, CANDIDATOS_MOCK[0])])
    assert t is None
    assert registros[0].situacao == "falhou"
    assert FinancialAgent().evaluate(proposta_financeira(p, CANDIDATOS_MOCK[0], t)).status == "dados_insuficientes"


@pytest.mark.anyio
async def test_falha_dos_mapas_nao_se_transforma_em_custo_zero(monkeypatch, mapas_simulados):
    async def falhar(*args):
        raise transport.ErroTransporte("Mapas indisponíveis")

    monkeypatch.setattr(transport.MapasTransporte, "buscar_rota_api", falhar)
    gateway, p = AgentGateway(SETTINGS, mapas_simulados), pedido()
    (t,), registros = await gateway.em_paralelo([gateway.transporte(p, CANDIDATOS_MOCK[0])])
    assert t is None and registros[0].situacao == "falhou"
    f = FinancialAgent().evaluate(proposta_financeira(p, CANDIDATOS_MOCK[0], t))
    assert f.status == "dados_insuficientes" and f.total_centavos is None


@pytest.mark.anyio
async def test_custo_desconhecido_no_novo_contrato_permanece_pendente(monkeypatch, mapas_simulados):
    async def calcular_sem_custo(*args, **kwargs):
        return {"meio": "carro", "custo_total_centavos": None}

    monkeypatch.setattr(transport, "calcular_transporte", calcular_sem_custo)
    p = pedido()
    t = await AgentGateway(SETTINGS, mapas_simulados)._transporte_real(p, CANDIDATOS_MOCK[0])
    f = FinancialAgent().evaluate(proposta_financeira(p, CANDIDATOS_MOCK[0], t))
    assert f.total_centavos is None and f.status == "dados_insuficientes"


@pytest.mark.anyio
@pytest.mark.parametrize("meio,teto", [("carro", 938), ("onibus", 2400)])
async def test_duas_fases_do_planejador_usam_transporte_e_financeiro_reais(meio, teto, monkeypatch, quinta_simulada, mapas_simulados):
    # Um passeio aberto e uma alternativa coberta gratuita, para isolar o transporte.
    coberto = CANDIDATOS_MOCK[1].model_copy(update={
        "preco_minimo": CANDIDATOS_MOCK[0].preco_minimo,
        "preco_maximo": CANDIDATOS_MOCK[0].preco_maximo,
        "preco_minimo_centavos": 0, "preco_maximo_centavos": 0,
    })
    monkeypatch.setattr(mocks, "CANDIDATOS_MOCK", [CANDIDATOS_MOCK[0], coberto])
    p = Planner(AgentGateway(SETTINGS, mapas_simulados), PlannerLLM(SETTINGS), SessionStore())
    plano = await p.planejar(pedido(meio, data=quinta_simulada, teto=teto).model_copy(
        update={"mensagem": "Quero um passeio ao ar livre"}))
    sugestao, = plano.sugestoes
    assert sugestao.codigo == CANDIDATOS_MOCK[0].codigo
    assert sugestao.status_financeiro == "aprovado" and sugestao.custo_total_centavos == teto
    assert all(r.situacao == "ok" and r.fonte == "real" for r in plano.agentes if r.agente in {"transporte", "financeiro"})
    detalhe = await p.detalhar(DetailRequest(session_id=plano.session_id, opcao=1))
    assert detalhe.plano_b_chuva.codigo == coberto.codigo
    for custos in (sugestao.custos, detalhe.custos, detalhe.plano_b_chuva.custos):
        assert custos.status == "aprovado"
        assert custos.total_centavos == teto
        assert custos.saldo_restante_centavos == 0
        assert custos.excedente_orcamento_centavos == 0


@pytest.mark.anyio
async def test_deficit_de_um_centavo_bloqueia_sugestao_e_detalhamento(monkeypatch, quinta_simulada, mapas_simulados):
    monkeypatch.setattr(mocks, "CANDIDATOS_MOCK", [CANDIDATOS_MOCK[0]])
    gateway = AgentGateway(SETTINGS, mapas_simulados)
    planner = Planner(gateway, PlannerLLM(SETTINGS), SessionStore())

    insuficiente = await planner.planejar(pedido(data=quinta_simulada, teto=937))
    assert insuficiente.sugestoes == []
    avaliacao, = insuficiente.avaliacoes_financeiras
    assert avaliacao.resultado.total_centavos == 938

    aprovado = await planner.planejar(pedido(data=quinta_simulada, teto=938))
    sugestao, = aprovado.sugestoes
    assert sugestao.status_financeiro == "aprovado"

    avaliacoes_detalhe = []
    avaliar_real = gateway._financeiro_real

    async def registrar_avaliacao(proposta):
        resultado = await avaliar_real(proposta)
        avaliacoes_detalhe.append(resultado)
        return resultado

    # A reavaliação consulta o preço de novo. R$ 6,20/L eleva o custo para 939 centavos.
    monkeypatch.setattr(gateway, "_financeiro_real", registrar_avaliacao)
    monkeypatch.setitem(combustivel_pbev_df.PRECO_MEDIO_ANP_DF_CENTAVOS, "gasolina", 620)
    with pytest.raises(AssistantError, match="revisao_necessaria") as erro:
        await planner.detalhar(DetailRequest(session_id=aprovado.session_id, opcao=sugestao.opcao))
    assert erro.value.status == 409
    detalhe, = avaliacoes_detalhe
    assert detalhe.total_centavos == 939
    for custos in (avaliacao.resultado, detalhe):
        assert custos.status == "revisao_necessaria"
        assert custos.saldo_restante_centavos == -1
        assert custos.excedente_orcamento_centavos == 1


def eventos_de_log(caplog, evento):
    return [json.loads(r.message) for r in caplog.records
            if r.name == "uvicorn.error" and r.message.startswith("{") and f'"{evento}"' in r.message]


@pytest.mark.anyio
@pytest.mark.parametrize("coordenadas,esperado", [((-15.8211, -47.9178), True), ((None, None), False)])
async def test_log_do_transporte_diz_se_usou_coordenadas_sem_endereco(monkeypatch, caplog, coordenadas, esperado):
    # Issue #99: com coordenadas, o OSRM recebe o ponto do evento e o Nominatim não é chamado.
    import logging

    geocodificados = []

    urls = []

    def mapas(request):
        if request.url.host == "geo.example":
            geocodificados.append(request.url.params["q"].removesuffix(", DF, Brasil"))
            return httpx.Response(200, json=[{"lon": "-47.9", "lat": "-15.8"}])
        urls.append(str(request.url))
        return httpx.Response(200, json={"code": "Ok", "routes": [{"distance": 12000, "duration": 1500}]})

    monkeypatch.setattr(transport.MapasTransporte, "buscar_rota_api", BUSCAR_ROTA_REAL)
    lat, lon = coordenadas
    candidato = CANDIDATOS_MOCK[0].model_copy(update={
        "latitude": lat, "longitude": lon, "endereco": "SEPS 713/913, Lote E, Asa Sul"})
    async with httpx.AsyncClient(transport=httpx.MockTransport(mapas)) as client:
        gateway = AgentGateway(replace(SETTINGS, nominatim_url=GEOCODIFICADOR_TESTE), client)
        with caplog.at_level(logging.INFO, logger="uvicorn.error"):
            (estimativa,), (status,) = await gateway.em_paralelo([gateway.transporte(pedido(), candidato)])

    assert status.situacao == "ok" and estimativa.distancia_km == 12.0
    if esperado:
        # Só a origem (texto) passa pelo Nominatim; o destino vai direto ao OSRM.
        assert geocodificados == ["Taguatinga"] and ";-47.9178,-15.8211?" in urls[-1]
    else:
        assert geocodificados == ["Taguatinga", candidato.regiao_administrativa]
    registro, = eventos_de_log(caplog, "planner_agente")
    assert registro["agente"] == "transporte" and registro["destino_por_coordenadas"] is esperado
    assert "SEPS" not in json.dumps(registro) and "-15.8211" not in json.dumps(registro)


@pytest.mark.anyio
async def test_log_do_transporte_simulado_nao_indica_coordenadas(caplog):
    # Revisão do PR #123 (P3): o mock calcula pela RA, então o log não pode dizer que usou coordenadas.
    import logging

    gateway = AgentGateway(PlannerSettings(agents_mode="real", mock_agents=frozenset({"transporte"}), llm_mode="fake"))
    candidato = CANDIDATOS_MOCK[0].model_copy(update={"latitude": -15.8211, "longitude": -47.9178})
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        (_,), (status,) = await gateway.em_paralelo([gateway.transporte(pedido(), candidato)])

    assert status.situacao == "ok" and status.fonte == "mock"
    registro, = eventos_de_log(caplog, "planner_agente")
    assert registro["destino_por_coordenadas"] is False
