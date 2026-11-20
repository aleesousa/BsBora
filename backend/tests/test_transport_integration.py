"""Contrato real Transporte -> Planejador -> Financeiro; somente mapas são simulados."""

from datetime import timedelta
from urllib.parse import parse_qs, urlparse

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
BUSCAR_ROTA = transport.buscar_rota_api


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
@pytest.mark.parametrize("encontra_local", [True, False])
async def test_rota_usa_o_endereco_ou_nome_do_local_e_descarta_destino_administrativo(monkeypatch, encontra_local):
    origem = "Praça do Relógio, Taguatinga"
    endereco = "Campus Darcy Ribeiro, ICC Central, Asa Norte, Brasília - DF"
    candidato = CANDIDATOS_MOCK[1].model_copy(update={
        "nome": "Museu de Geociências da Universidade de Brasília (UnB)", "endereco": endereco,
    })
    consultas = []
    rotas = []
    respostas = {
        f"{origem}, DF, Brasil": [{"lon": "-48.05", "lat": "-15.83"}],
        "Campus Darcy Ribeiro, ICC Central, Asa Norte, Brasília, DF, Brasil": [{"type": "administrative"}],
        "Museu de Geociências, Brasília, DF, Brasil": [{"lon": "-47.86", "lat": "-15.76"}] if encontra_local else [],
    }

    class Resposta:
        def __init__(self, dados):
            self.dados = dados

        def raise_for_status(self):
            pass

        def json(self):
            return self.dados

    def consultar(url, **kwargs):
        parsed = urlparse(url)
        if parsed.hostname == "nominatim.openstreetmap.org":
            consulta, = parse_qs(parsed.query)["q"]
            consultas.append(consulta)
            return Resposta(respostas[consulta])
        rotas.append(f"{parsed.path};{parsed.params}")
        return Resposta({"code": "Ok", "routes": [{"distance": 26400, "duration": 1920}]})

    monkeypatch.setattr(transport, "buscar_rota_api", BUSCAR_ROTA)
    monkeypatch.setattr(transport.requests, "get", consultar)
    monkeypatch.setattr(transport.time, "sleep", lambda _: None)
    gateway = AgentGateway(SETTINGS)
    p = pedido().model_copy(update={"origem": origem})
    (estimativa,), registros = await gateway.em_paralelo([gateway.transporte(p, candidato)])

    assert consultas == list(respostas)
    if encontra_local:
        assert rotas == ["/route/v1/driving/-48.05,-15.83;-47.86,-15.76"]
        assert (estimativa.distancia_km, estimativa.tempo_estimado_min) == (26.4, 32)
        assert "sem trânsito em tempo real" in estimativa.trechos[0].observacao
    else:
        assert rotas == []
        assert estimativa is None and registros[0].situacao == "falhou"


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
    ("2026-11-19", 2, 2200), ("2026-11-19", 6, 6600),
    ("2026-11-22", 2, 0), ("2026-11-20", 2, 0),
])
async def test_onibus_recebe_data_iso_e_inclui_duas_tarifas_do_grupo(data, participantes, esperado):
    p = pedido("onibus", participantes, data, teto=esperado)
    t = await AgentGateway(SETTINGS)._transporte_real(p, CANDIDATOS_MOCK[0])
    assert [trecho.sentido for trecho in t.trechos] == ["ida", "volta"]
    f = FinancialAgent().evaluate(proposta_financeira(p, CANDIDATOS_MOCK[0], t))
    assert f.status == "aprovado"
    assert f.total_centavos == esperado
    assert all("rotas de carro" in c.observacao for c in f.custos_discriminados[1:])
    assert "mesma tarifa da ida" in f.custos_discriminados[-1].observacao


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
@pytest.mark.parametrize("meio,teto", [("carro", 1300), ("onibus", 2200)])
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
