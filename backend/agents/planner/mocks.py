"""Agentes falsos para testar o Planejador sem Supabase, Ollama nem APIs externas.

Cada função tem a mesma assinatura do adaptador real em agents.py, então trocar
mock por real é só mudar PLANNER_AGENTS_MODE ou PLANNER_MOCK_AGENTS.
Os dados são fictícios: não usar para recomendar passeios de verdade.
"""

from datetime import date
from decimal import Decimal

from ..contracts import EventCandidate, EventsFilter, EventsResponse, FinancialRequest, FinancialResponse, WeatherForecast
from ..events import EventsAgent, ordenar_candidatos
from ..financial import FinancialAgent
from .schemas import PlanRequest, TransportEstimate, TransportLeg

VERIFICADO = date(2026, 11, 1)
FONTE = "https://exemplo.invalid/bsbora-mock"


def _candidato(codigo, nome, categoria, regiao, ambiente, preco, duracao, descricao):
    centavos = None if preco is None else int(preco * 100)
    return EventCandidate(
        codigo=codigo, nome=nome, descricao=descricao, categoria=categoria,
        regiao_administrativa=regiao, endereco=regiao, horarios="09:00-18:00",
        preco_minimo=None if preco is None else Decimal(str(preco)),
        preco_maximo=None if preco is None else Decimal(str(preco)),
        preco_minimo_centavos=centavos, preco_maximo_centavos=centavos,
        ambiente=ambiente, adequado_criancas=True, acessibilidade="rampa de acesso",
        duracao_estimada_minutos=duracao, fonte_url=FONTE, verificado_em=VERIFICADO,
    )


CANDIDATOS_MOCK = [
    _candidato("mock-parque", "Parque Fictício da Cidade", "natureza", "Plano Piloto", "aberto", 0, 180,
               "Parque urbano com trilhas, lago e área de piquenique."),
    _candidato("mock-museu", "Museu Fictício de Arte", "cultura", "Plano Piloto", "coberto", 10, 120,
               "Exposições de arte contemporânea e visitas guiadas."),
    _candidato("mock-cachoeira", "Cachoeira Fictícia", "natureza", "Sobradinho", "aberto", 25, 240,
               "Trilha leve até uma cachoeira, com área de banho."),
    _candidato("mock-teatro", "Teatro Fictício Popular", "cultura", "Taguatinga", "coberto", 30, 150,
               "Peças de teatro e apresentações musicais aos fins de semana."),
    _candidato("mock-feira", "Feira Fictícia de Artesanato", "gastronomia", "Guará", "aberto", 0, 120,
               "Feira com artesanato local e comidas típicas."),
]

# Distâncias fictícias a partir de qualquer origem, por Região Administrativa de destino.
DISTANCIAS_KM = {"Plano Piloto": 20.0, "Sobradinho": 35.0, "Taguatinga": 8.0, "Guará": 12.0}


async def rag(pedido: PlanRequest) -> list[str]:
    """Devolve códigos em ordem de relevância, como o RAG semântico faria."""
    texto = pedido.mensagem.casefold()
    return sorted((c.codigo for c in CANDIDATOS_MOCK),
                  key=lambda codigo: 0 if any(p in codigo for p in texto.split()) else 1)


async def eventos(filtros: EventsFilter, *, ranking: list[str] | None = None,
                  previsao: WeatherForecast | None = None) -> EventsResponse:
    avisos: list[str] = []
    candidatos = EventsAgent.filtrar_candidatos(CANDIDATOS_MOCK, filtros, avisos)
    candidatos = ordenar_candidatos(candidatos, ranking, previsao, filtros.query)[:filtros.limite]
    return EventsResponse(
        execution_id=filtros.execution_id, total_encontrados=len(candidatos),
        candidatos=candidatos, filtros_aplicados=filtros, mensagens_aviso=avisos, previsao_clima=previsao,
        status="ok" if candidatos else "no_match",
        situacao="ok" if candidatos else "dados_insuficientes",
    )


async def clima(pedido: PlanRequest) -> WeatherForecast:
    regiao_alvo = pedido.regiao or pedido.origem
    return WeatherForecast(
        regiao=regiao_alvo, data=pedido.data, status="disponivel",
        temperatura_maxima=29.0, temperatura_minima=18.0, probabilidade_chuva=60,
        precipitacao_mm=4.0, descricao_clima="Pancadas de chuva (mock)", chove=True,
        recomendacao_ambiente="coberto",
        aviso="Previsão fictícia de chuva à tarde: prefira opções cobertas como plano B.",
    )


async def transporte(pedido: PlanRequest, candidato: EventCandidate) -> TransportEstimate:
    # Cenário de teste da Semana 5: transporte de ida e volta estimado em R$ 12,00 (600 centavos cada trecho)
    # Permite sair após 18h e chegar antes das 19h (tempo estimado 20 minutos)
    origem = (pedido.origem or "").lower()
    if "teste" in origem and "semana 5" in origem:
        return TransportEstimate(
            meio=pedido.meio_transporte,
            distancia_km=9.0,
            tempo_estimado_min=20,
            custo_trecho_centavos=600,
            trechos=[
                TransportLeg(sentido="ida", valor_centavos=600, tipo_valor="estimado", fonte="Estimativa de transporte de ida"),
                TransportLeg(sentido="volta", valor_centavos=600, tipo_valor="estimado", fonte="Estimativa de transporte de volta"),
            ],
        )

    km = DISTANCIAS_KM.get(candidato.regiao_administrativa, 15.0)
    domingo = pedido.data.weekday() == 6
    custos = {
        "onibus": 0 if domingo else 550 * pedido.participantes,
        "carro": int(km / 10 * 650),
        "moto": int(km / 30 * 650),
        "uber": int(500 + km * 200),
    }
    return TransportEstimate(meio=pedido.meio_transporte, distancia_km=km,
                             tempo_estimado_min=int(km * 2), custo_trecho_centavos=custos[pedido.meio_transporte])


async def financeiro(proposta: FinancialRequest) -> FinancialResponse:
    # O Agente Financeiro real é determinístico e não depende de nada externo,
    # então o mock apenas o reutiliza para manter o contrato idêntico.
    return FinancialAgent().evaluate(proposta)
