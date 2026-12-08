"""Contrato real Transporte -> Planejador -> Financeiro; somente mapas são simulados."""

from datetime import timedelta
import json

import pytest

from backend.agents import transport
from backend.agents.financial import FinancialAgent
from backend.agents.planner import AgentGateway, Planner, PlannerLLM, PlannerSettings, SessionStore
from backend.agents.planner.financial_proposals import proposta_financeira
from backend.agents.planner import mocks
from backend.agents.planner.mocks import CANDIDATOS_MOCK
from backend.agents.planner.schemas import DetailRequest, PlanRequest
from backend.contracts import today_local

SETTINGS = PlannerSettings(agents_mode="real", mock_agents=frozenset({"rag", "eventos", "clima"}), llm_mode="fake")
BUSCAR_ROTA_REAL = transport.buscar_rota_api


def pedido(meio="carro", participantes=2, data="2026-11-19", teto=10000):
    return PlanRequest(mensagem="Visitar parque", origem="Taguatinga", data=data,
                       participantes=participantes, orcamento_centavos=teto, meio_transporte=meio)


@pytest.fixture(autouse=True)
def mapas_simulados(monkeypatch):
    def rota(origem, destino):
        assert origem == "Taguatinga"
        return 10.0, 20

    monkeypatch.setattr(transport, "buscar_rota_api", rota)


@pytest.mark.anyio
async def test_reuso_de_transporte_distingue_coordenadas_na_mesma_regiao(monkeypatch):
    primeira = (-15.8, -47.9)
    segunda = (-15.81, -47.91)
    distancias = {primeira: 10.0, segunda: 15.0, None: 20.0}
    consultas = []

    def rota(origem, destino, coord_destino=None):
        consultas.append(coord_destino)
        return distancias[coord_destino], 20

    monkeypatch.setattr(transport, "buscar_rota_api", rota)
    base = CANDIDATOS_MOCK[0]
    candidatos = [base.model_copy(update={"codigo": f"coord-{i}", "latitude": lat, "longitude": lon})
                  for i, (lat, lon) in enumerate([primeira, primeira, segunda, (primeira[0], None)])]
    planner = Planner(AgentGateway(SETTINGS), PlannerLLM(SETTINGS), SessionStore())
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

    def geocodificar(endereco):
        assert endereco == candidato.regiao_administrativa
        return "-47.9,-15.8"

    class RespostaOSRM:
        def raise_for_status(self):
            pass

        def json(self):
            return {"code": "Ok", "routes": [{"distance": 10000, "duration": 1200}]}

    def obter_rota(url, timeout):
        assert "-47.929254,-15.813146;-47.9,-15.8?" in url
        return RespostaOSRM()

    monkeypatch.setattr(transport, "buscar_rota_api", BUSCAR_ROTA_REAL)
    monkeypatch.setattr(transport, "obter_coordenadas", geocodificar)
    monkeypatch.setattr(transport.requests, "get", obter_rota)
    estimativa = await AgentGateway(SETTINGS)._transporte_real(p, candidato)
    assert estimativa.distancia_km == 10.0
    assert estimativa.tempo_estimado_min == 20


@pytest.mark.anyio
@pytest.mark.parametrize("meio,participantes,esperado", [
    ("carro", 2, 1300), ("carro", 6, 2600),
    ("moto", 2, 433), ("moto", 6, 1299),
    ("uber", 2, 4500), ("uber", 6, 9000),
])
async def test_total_de_ida_e_volta_entra_uma_vez_sem_converter_centavos(meio, participantes, esperado):
    p = pedido(meio, participantes, teto=esperado)
    t = await AgentGateway(SETTINGS)._transporte_real(p, CANDIDATOS_MOCK[0])
    assert t.distancia_km == 10.0
    assert t.tempo_estimado_min == 20
    assert t.custo_trecho_centavos is None
    assert len(t.trechos) == 1
    assert t.trechos[0].sentido == "ida_e_volta"
    assert t.trechos[0].valor_centavos == esperado
    f = FinancialAgent().evaluate(proposta_financeira(p, CANDIDATOS_MOCK[0], t))
    assert f.status == "aprovado"
    assert f.total_centavos == esperado
    assert f.saldo_restante_centavos == 0
    assert f.custos_discriminados[1].quantidade == 1


@pytest.mark.anyio
@pytest.mark.parametrize("data,participantes,esperado", [
    ("2026-11-19", 2, 2400), ("2026-11-19", 6, 7200),
    ("2026-11-22", 2, 0), ("2026-11-20", 2, 0),
])
async def test_onibus_recebe_data_iso_e_conta_ida_e_volta_uma_vez(data, participantes, esperado):
    p = pedido("onibus", participantes, data, teto=esperado)
    t = await AgentGateway(SETTINGS)._transporte_real(p, CANDIDATOS_MOCK[0])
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
async def test_valor_invalido_do_transporte_nao_e_coagido_nem_aprovado(monkeypatch, valor):
    monkeypatch.setattr(transport, "calcular_transporte", lambda *args: {
        "meio": "carro", "custo_total_centavos": valor,
    })
    gateway, p = AgentGateway(SETTINGS), pedido()
    (t,), registros = await gateway.em_paralelo([gateway.transporte(p, CANDIDATOS_MOCK[0])])
    assert t is None
    assert registros[0].situacao == "falhou"
    assert FinancialAgent().evaluate(proposta_financeira(p, CANDIDATOS_MOCK[0], t)).status == "dados_insuficientes"


@pytest.mark.anyio
async def test_falha_dos_mapas_nao_se_transforma_em_custo_zero(monkeypatch):
    def falhar(*args):
        raise RuntimeError("Mapas indisponíveis")

    monkeypatch.setattr(transport, "buscar_rota_api", falhar)
    gateway, p = AgentGateway(SETTINGS), pedido()
    (t,), registros = await gateway.em_paralelo([gateway.transporte(p, CANDIDATOS_MOCK[0])])
    assert t is None and registros[0].situacao == "falhou"
    f = FinancialAgent().evaluate(proposta_financeira(p, CANDIDATOS_MOCK[0], t))
    assert f.status == "dados_insuficientes" and f.total_centavos is None


@pytest.mark.anyio
async def test_custo_desconhecido_no_novo_contrato_permanece_pendente(monkeypatch):
    monkeypatch.setattr(transport, "calcular_transporte", lambda *args: {"meio": "carro", "custo_total_centavos": None})
    p = pedido()
    t = await AgentGateway(SETTINGS)._transporte_real(p, CANDIDATOS_MOCK[0])
    f = FinancialAgent().evaluate(proposta_financeira(p, CANDIDATOS_MOCK[0], t))
    assert f.total_centavos is None and f.status == "dados_insuficientes"


@pytest.mark.anyio
@pytest.mark.parametrize("meio,teto", [("carro", 1300), ("onibus", 2400)])
async def test_duas_fases_do_planejador_usam_transporte_e_financeiro_reais(meio, teto, monkeypatch):
    # Um passeio aberto e uma alternativa coberta gratuita, para isolar o transporte.
    coberto = CANDIDATOS_MOCK[1].model_copy(update={
        "preco_minimo": CANDIDATOS_MOCK[0].preco_minimo,
        "preco_maximo": CANDIDATOS_MOCK[0].preco_maximo,
        "preco_minimo_centavos": 0, "preco_maximo_centavos": 0,
    })
    monkeypatch.setattr(mocks, "CANDIDATOS_MOCK", [CANDIDATOS_MOCK[0], coberto])
    p = Planner(AgentGateway(SETTINGS), PlannerLLM(SETTINGS), SessionStore())
    hoje = today_local()
    quinta = hoje + timedelta(days=(3 - hoje.weekday()) % 7 or 7)
    plano = await p.planejar(pedido(meio, data=quinta, teto=teto).model_copy(
        update={"mensagem": "Quero um passeio ao ar livre"}))
    assert [s.codigo for s in plano.sugestoes] == [CANDIDATOS_MOCK[0].codigo]
    assert all(s.status_financeiro == "aprovado" and s.custo_total_centavos == teto for s in plano.sugestoes)
    assert all(r.situacao == "ok" and r.fonte == "real" for r in plano.agentes if r.agente in {"transporte", "financeiro"})
    detalhe = await p.detalhar(DetailRequest(session_id=plano.session_id, opcao=1))
    assert detalhe.custos.status == "aprovado" and detalhe.custos.total_centavos == teto
    assert detalhe.plano_b_chuva.codigo == coberto.codigo
    assert detalhe.plano_b_chuva.custos.status == "aprovado"
    assert detalhe.plano_b_chuva.custos.total_centavos == teto


def eventos_de_log(caplog, evento):
    return [json.loads(r.message) for r in caplog.records
            if r.name == "uvicorn.error" and r.message.startswith("{") and f'"{evento}"' in r.message]


@pytest.mark.anyio
@pytest.mark.parametrize("coordenadas,esperado", [((-15.8211, -47.9178), True), ((None, None), False)])
async def test_log_do_transporte_diz_se_usou_coordenadas_sem_endereco(monkeypatch, caplog, coordenadas, esperado):
    # Issue #99: com coordenadas, o OSRM recebe o ponto do evento e o Nominatim não é chamado.
    import logging

    geocodificados = []

    def geocodificar(endereco):
        geocodificados.append(endereco)
        return "-47.9,-15.8"

    class RespostaOSRM:
        def raise_for_status(self):
            pass

        def json(self):
            return {"code": "Ok", "routes": [{"distance": 12000, "duration": 1500}]}

    urls = []

    def obter_rota(url, timeout):
        urls.append(url)
        return RespostaOSRM()

    monkeypatch.setattr(transport, "buscar_rota_api", BUSCAR_ROTA_REAL)
    monkeypatch.setattr(transport, "obter_coordenadas", geocodificar)
    monkeypatch.setattr(transport.requests, "get", obter_rota)
    lat, lon = coordenadas
    candidato = CANDIDATOS_MOCK[0].model_copy(update={
        "latitude": lat, "longitude": lon, "endereco": "SEPS 713/913, Lote E, Asa Sul"})
    gateway = AgentGateway(SETTINGS)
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
