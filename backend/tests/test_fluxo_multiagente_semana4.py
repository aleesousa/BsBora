"""Testes de Integração do Fluxo Multiagente da Semana 4 (BSBora).

Valida os requisitos centrais definidos no Trello:
1. Fluxo sequencial com dependência de dados:
   Usuário pergunta -> Eventos busca -> Transporte calcula -> Financeiro valida.
2. Validação estrita do formato de dados JSON que o Agente Financeiro recebe
   a partir dos cálculos do Agente de Transporte e dos candidatos de Eventos.
3. Ciclos de revisão orçamentária determinística por centavos inteiros.
4. Resiliência do fluxo sob contingência de transporte ou catálogo (RNF05).
"""

from decimal import Decimal
import json
import pytest

from backend.agents.contracts import (
    EventCandidate,
    EventsFilter,
    EventsResponse,
    FinancialCost,
    FinancialRequest,
    FinancialResponse,
)
from backend.agents.events import EventsAgent
from backend.agents.financial import FinancialAgent
from backend.agents.planner.orchestrator import proposta_financeira
from backend.agents.planner.schemas import PlanRequest, TransportEstimate, TransportLeg
from backend.agents.transport import (
    calcular_carro,
    calcular_moto,
    calcular_onibus,
    calcular_uber,
)
from backend.config import Settings
from backend.contracts import today_local
from dados.scraper import combustivel_pbev_df


DEMO_SETTINGS = Settings(catalog_source="demo")


# ==============================================================================
# 1. Teste do Fluxo Ponta a Ponta: Eventos -> Transporte -> Financeiro
# ==============================================================================


@pytest.mark.anyio
async def test_fluxo_completo_eventos_transporte_financeiro_aprovado(monkeypatch):
    """Cenário feliz: usuário busca passeio cultural no domingo com ônibus (tarifa zero)."""
    # 1. Usuário pergunta / formula pedido
    pedido = PlanRequest(
        mensagem="Quero um passeio cultural no domingo saindo de Taguatinga",
        origem="Taguatinga",
        data=today_local(),
        participantes=2,
        orcamento_centavos=10000,  # R$ 100,00
        meio_transporte="onibus",
        categorias=["cultura"],
    )

    # 2. Agente de Eventos busca candidatos
    agent_eventos = EventsAgent(DEMO_SETTINGS)
    filtros = EventsFilter(
        categorias=pedido.categorias,
        data_desejada=pedido.data,
        preco_maximo=Decimal(pedido.orcamento_centavos) / 100 / pedido.participantes,
        checar_clima=False,
    )

    # Mock de cliente httpx para rodar no sandbox sem rede
    import httpx

    async with httpx.AsyncClient() as client:
        resp_eventos = await agent_eventos.discover(filtros, client)

    assert resp_eventos.status == "ok"
    assert len(resp_eventos.candidatos) > 0
    candidato = resp_eventos.candidatos[0]
    assert isinstance(candidato, EventCandidate)

    # 3. Agente de Transporte calcula rota e custo
    # Domingo em Brasília = Tarifa Zero (R$ 0,00)
    is_domingo = True
    custo_onibus = calcular_onibus(pedido.participantes, is_domingo)
    assert custo_onibus == 0.0

    estimativa_transporte = TransportEstimate(
        meio="onibus",
        distancia_km=22.4,
        tempo_estimado_min=45,
        custo_trecho_centavos=int(round(Decimal(str(custo_onibus)) * 100)),
    )
    assert estimativa_transporte.custo_trecho_centavos == 0

    # 4. Orquestrador monta a proposta financeira no formato exigido
    proposta = proposta_financeira(pedido, candidato, estimativa_transporte)
    assert isinstance(proposta, FinancialRequest)
    assert proposta.participantes == 2
    assert proposta.orcamento_disponivel_centavos == 10000

    # 5. Agente Financeiro valida a proposta
    agent_financeiro = FinancialAgent()
    avaliacao = agent_financeiro.evaluate(proposta)

    assert isinstance(avaliacao, FinancialResponse)
    assert avaliacao.status == "aprovado"
    assert avaliacao.excedente_orcamento_centavos in (0, None)
    assert avaliacao.total_centavos is not None
    assert avaliacao.total_centavos <= pedido.orcamento_centavos
    assert avaliacao.saldo_restante_centavos is not None
    assert avaliacao.saldo_restante_centavos >= 0


# ==============================================================================
# 2. Validação Estrita do Formato JSON Recebido pelo Agente Financeiro
# ==============================================================================


def test_validacao_estrita_json_transporte_para_financeiro():
    """Valida se o JSON entregue ao Agente Financeiro atende ao contrato de dados exato."""
    # Simulação da resposta do Agente de Transporte da Larissa
    transporte_dict = {
        "meio": "uber",
        "distancia_km": 19.8,
        "tempo_estimado_min": 28,
        "custo_total_brl": 44.60,
    }

    # Conversão para centavos inteiros (regra arquitetural do BSBora)
    trecho_centavos = int(round(Decimal(str(transporte_dict["custo_total_brl"])) * 100))
    assert trecho_centavos == 4460

    # Montagem do payload JSON do Financeiro
    payload_financeiro = {
        "participantes": 2,
        "orcamento_disponivel_centavos": 15000,
        "custos": [
            {
                "descricao": "Entrada: Exposição Cultural",
                "categoria": "entradas",
                "valor_centavos": 2000,
                "incidencia": "por_pessoa",
            },
            {
                "descricao": "Transporte (ida)",
                "categoria": "transporte",
                "valor_centavos": trecho_centavos,
                "incidencia": "grupo",
            },
            {
                "descricao": "Transporte (volta)",
                "categoria": "transporte",
                "valor_centavos": trecho_centavos,
                "incidencia": "grupo",
            },
        ],
    }

    # Validação com Pydantic v2 (rejeita dados inconsistentes ou float)
    request_validado = FinancialRequest.model_validate(payload_financeiro)
    assert request_validado.participantes == 2
    assert request_validado.custos is not None
    assert len(request_validado.custos) == 3

    # Checagem de tipos estritos
    for custo in request_validado.custos:
        assert isinstance(custo.valor_centavos, int)
        assert custo.categoria in ("entradas", "transporte", "alimentacao", "outros")
        assert custo.incidencia in ("por_pessoa", "grupo")

    # Execução do cálculo determinístico pelo FinancialAgent
    avaliacao = FinancialAgent().evaluate(request_validado)
    assert avaliacao.status == "aprovado"

    # Custo esperado:
    # Entradas: 2 pessoas * 2000 centavos = 4000 centavos (R$ 40,00)
    # Transporte: 4460 (ida) + 4460 (volta) = 8920 centavos (R$ 89,20)
    # Total: 4000 + 8920 = 12920 centavos (R$ 129,20)
    assert avaliacao.total_centavos == 12920
    assert avaliacao.totais_por_categoria_centavos["entradas"] == 4000
    assert avaliacao.totais_por_categoria_centavos["transporte"] == 8920
    assert avaliacao.saldo_restante_centavos == 15000 - 12920  # 2080 centavos


# ==============================================================================
# 3. Teste de Estouro Orçamentário e Ciclo de Substituição
# ==============================================================================


def test_fluxo_revisao_necessaria_por_estouro_orcamentario():
    """Valida identificação de estouro quando transporte ou entradas ultrapassam o teto."""
    # Orçamento baixo: R$ 50,00 (5000 centavos) para 4 pessoas
    pedido = PlanRequest(
        mensagem="Passeio em grupo de 4 amigos",
        origem="Planaltina",
        data=today_local(),
        participantes=4,
        orcamento_centavos=5000,
        meio_transporte="uber",
    )

    # O Transporte retorna centavos para o grupo, incluindo ida e volta.
    custo_uber = calcular_uber(distancia_ida_km=40.0, pessoas=4)
    assert custo_uber == 16500  # R$ 5,00 + (80 km * R$ 2,00)

    candidato = EventCandidate(
        codigo="EVT-SHOW-01",
        nome="Festival Independente de Música",
        descricao="Show na Asa Sul",
        categoria="Show",
        regiao_administrativa="Plano Piloto",
        endereco="Setor Comercial Sul",
        ambiente="coberto",
        preco_minimo=Decimal("15.00"),
        preco_maximo=Decimal("15.00"),
        preco_minimo_centavos=1500,
        preco_maximo_centavos=1500,
        custo_base_tipo="por_pessoa",
        fonte_url="https://sympla.com.br/exemplo",
        verificado_em=today_local(),
    )

    estimativa_transporte = TransportEstimate(
        meio="uber",
        distancia_km=40.0,
        tempo_estimado_min=50,
        trechos=[TransportLeg(sentido="ida_e_volta", valor_centavos=custo_uber)],
    )

    proposta = proposta_financeira(pedido, candidato, estimativa_transporte)
    avaliacao = FinancialAgent().evaluate(proposta)

    # Custos:
    # Entradas: 4 * 1500 = 6000 centavos
    # Uber ida e volta: 16500 centavos, contado uma vez.
    # Total: 22500 centavos (R$ 225,00) > orçamento de R$ 50,00
    assert avaliacao.status == "revisao_necessaria"
    assert avaliacao.excedente_orcamento_centavos == 22500 - 5000  # 17500 centavos (R$ 175,00 de excesso)
    assert avaliacao.saldo_restante_centavos == -17500
    assert any("Reduzir os gastos em pelo menos 17500 centavos" in orientacao
               for orientacao in avaliacao.restricoes_nova_proposta.orientacoes)


# ==============================================================================
# 4. Teste do Fluxo com Eventos Geek e Luderias do Novo Catálogo
# ==============================================================================


def test_fluxo_com_evento_geek_luderia(monkeypatch):
    """Valida fluxo de ponta a ponta com espaço geek (day use por pessoa + transporte)."""
    # Usuário quer jogar board games saindo de Águas Claras para a Asa Sul (Ludoteca BGC)
    participantes = 3
    orcamento = 18000  # R$ 180,00

    candidato_luderia = EventCandidate(
        codigo="PSS-187",
        nome="Ludoteca BGC",
        descricao="Acervo com centenas de jogos de tabuleiro modernos e monitores.",
        categoria="Geek, Jogos, Cultura",
        regiao_administrativa="Plano Piloto",
        endereco="CLS 315 Bloco B Loja 23, Asa Sul",
        ambiente="coberto",
        preco_minimo=Decimal("25.00"),
        preco_maximo=Decimal("25.00"),
        preco_minimo_centavos=2500,  # R$ 25,00 day use
        preco_maximo_centavos=2500,
        custo_base_tipo="por_pessoa",
        fonte_url="https://ludotecabgc.com.br",
        verificado_em="2026-11-18",
    )

    # Carro particular de Águas Claras até Asa Sul: ~18 km
    distancia = 18.0
    monkeypatch.setitem(combustivel_pbev_df.PRECO_MEDIO_ANP_DF_CENTAVOS, "gasolina", 619)
    monkeypatch.setitem(combustivel_pbev_df.TABELA_PBEV_KM_POR_LITRO["hatch_compacto"], "gasolina",
                        {"urbano": 13.2, "rodoviario": 15.4})
    custo_gasolina = calcular_carro(distancia_ida_km=distancia, pessoas=participantes)
    assert custo_gasolina == 1583  # 36 km / 14,08 km/L × 619 centavos/L.

    pedido = PlanRequest(
        mensagem="Tarde jogando board games modernos",
        origem="Águas Claras",
        data="2026-11-19",
        participantes=participantes,
        orcamento_centavos=orcamento,
        meio_transporte="carro",
    )

    transporte = TransportEstimate(
        meio="carro",
        distancia_km=distancia,
        tempo_estimado_min=25,
        trechos=[TransportLeg(sentido="ida_e_volta", valor_centavos=custo_gasolina)],
    )

    proposta = proposta_financeira(pedido, candidato_luderia, transporte)
    avaliacao = FinancialAgent().evaluate(proposta)

    # Entradas: 3 × 2500 centavos. Transporte: 1583 centavos de ida e volta para o grupo.
    assert avaliacao.status == "aprovado"
    assert avaliacao.totais_por_categoria_centavos["transporte"] == 1583
    assert avaliacao.total_centavos == 9083
    assert avaliacao.saldo_restante_centavos == 8917


# ==============================================================================
# 5. Resiliência: Transporte Indisponível Gera "dados_insuficientes" (RNF05)
# ==============================================================================


def test_fluxo_resiliencia_transporte_indisponivel():
    """Quando o transporte falha, o Financeiro deve apontar dados faltantes sem quebrar."""
    pedido = PlanRequest(
        mensagem="Passeio cultural",
        origem="Planaltina",
        data=today_local(),
        participantes=2,
        orcamento_centavos=10000,
    )

    candidato = EventCandidate(
        codigo="PAS-001",
        nome="Museu Nacional",
        descricao="Museu de arte contemporânea e patrimônio de Brasília",
        categoria="Cultura",
        regiao_administrativa="Plano Piloto",
        preco_minimo_centavos=0,
        custo_base_tipo="por_pessoa",
        fonte_url="https://cultura.df.gov.br",
        verificado_em=today_local(),
    )

    # Transporte falhou ou ficou indisponível (None)
    proposta = proposta_financeira(pedido, candidato, transporte=None)
    avaliacao = FinancialAgent().evaluate(proposta)

    assert avaliacao.status == "dados_insuficientes"
    assert "custos[1].valor_centavos" in avaliacao.dados_faltantes
    assert "custos[2].valor_centavos" in avaliacao.dados_faltantes
    assert avaliacao.total_centavos is None
    assert any("Completar os dados faltantes" in orientacao
               for orientacao in avaliacao.restricoes_nova_proposta.orientacoes)
