"""Contratos pydantic do Agente Planejador.

Os contratos dos agentes de Eventos, Clima e Financeiro são reutilizados de
backend/agents/contracts.py. Aqui ficam apenas os modelos próprios do Planejador
e os do Transporte, que hoje devolve um dict sem contrato formal.
"""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..contracts import EventCandidate, FinancialResponse, WeatherForecast

Centavos = Annotated[int, Field(ge=0, strict=True)]
MeioTransporte = Literal["onibus", "carro", "moto", "uber"]
NomeAgente = Literal["rag", "eventos", "clima", "transporte", "financeiro"]


class PlannerContract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ---------------------------------------------------------------- Entrada do usuário

class PlanRequest(PlannerContract):
    """Pedido da fase 1: o que o usuário quer, quando, com quem e quanto pode gastar."""

    session_id: Annotated[str, Field(min_length=1, max_length=100)] | None = None
    mensagem: Annotated[str, Field(min_length=1, max_length=1000)]
    origem: Annotated[str, Field(min_length=1, max_length=200)] = Field(
        description="Endereço ou Região Administrativa de partida (ex.: 'Taguatinga')."
    )
    data: date
    participantes: Annotated[int, Field(ge=1, le=50, strict=True)] = 1
    orcamento_centavos: Centavos
    meio_transporte: MeioTransporte = "onibus"
    categorias: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=10)
    criancas: bool | None = None
    acessibilidade: Annotated[str, Field(max_length=100)] | None = None


class DetailRequest(PlannerContract):
    """Pedido da fase 2: qual das 3 opções o usuário escolheu."""

    session_id: Annotated[str, Field(min_length=1, max_length=100)]
    opcao: Annotated[int, Field(ge=1, le=3, strict=True)]


# ---------------------------------------------------------------- Respostas dos agentes

class TransportEstimate(PlannerContract):
    """Saída normalizada do Agente de Transporte (um trecho, origem -> destino)."""

    meio: MeioTransporte
    distancia_km: float | None = None
    tempo_estimado_min: int | None = None
    custo_trecho_centavos: Centavos


class AgentStatus(PlannerContract):
    """Registro de cada chamada a um agente, devolvido ao usuário para transparência."""

    agente: NomeAgente
    situacao: Literal["ok", "falhou", "timeout"]
    fonte: Literal["real", "mock"]
    duracao_ms: int
    detalhe: str | None = None


# ---------------------------------------------------------------- Fase 1

class Suggestion(PlannerContract):
    opcao: Annotated[int, Field(ge=1, le=3)]
    codigo: str
    nome: str
    motivo: str
    regiao_administrativa: str
    ambiente: str | None = None
    preco_entrada_centavos: Centavos | None = None
    transporte: TransportEstimate | None = None
    custo_total_centavos: Centavos | None = None
    status_financeiro: Literal["aprovado", "revisao_necessaria", "dados_insuficientes", "nao_avaliado"]
    fonte_url: str


class PlanResponse(PlannerContract):
    session_id: str
    sugestoes: list[Suggestion] = Field(max_length=3)
    clima: WeatherForecast | None = None
    agentes: list[AgentStatus]
    avisos: list[str] = Field(default_factory=list)
    llm: Literal["ollama", "fake", "deterministico"]


# ---------------------------------------------------------------- Fase 2

class ItineraryStep(PlannerContract):
    horario: Annotated[str, Field(pattern=r"^\d{2}:\d{2}$")]
    atividade: str
    observacao: str | None = None


class RainPlan(PlannerContract):
    """Plano B para chuva: alternativa coberta entre os candidatos já consultados."""

    codigo: str | None = None
    nome: str | None = None
    descricao: str


class Itinerary(PlannerContract):
    session_id: str
    opcao: int
    passeio: Suggestion
    data: date
    participantes: int
    etapas: list[ItineraryStep]
    custos: FinancialResponse | None = None
    plano_b_chuva: RainPlan
    clima: WeatherForecast | None = None
    avisos: list[str] = Field(default_factory=list)
    llm: Literal["ollama", "fake", "deterministico"]


# ---------------------------------------------------------------- Estado da sessão

class SessionState(BaseModel):
    """O que o Planejador guarda entre a fase 1 e a fase 2."""

    pedido: PlanRequest
    sugestoes: list[Suggestion]
    candidatos: list[EventCandidate]
    financeiro: dict[str, FinancialResponse] = Field(default_factory=dict)
    clima: WeatherForecast | None = None
