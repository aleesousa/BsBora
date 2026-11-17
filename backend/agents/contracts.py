"""Contratos de dados para o sistema multiagentes (Semana 4).

Define os modelos Pydantic para entrada e saída do Agente de Eventos/Entretenimento,
garantindo compatibilidade com o Orquestrador, Transporte, Financeiro e Planejador.
"""

from datetime import date, time
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class AgentContract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class EventsFilter(AgentContract):
    """Filtros de perfil recebidos pelo Agente de Eventos."""

    query: Annotated[str, Field(max_length=500)] | None = None
    regiao: Annotated[str, Field(max_length=100)] | None = None
    categorias: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=10)
    publico_alvo: Annotated[str, Field(max_length=50)] | None = None
    criancas: bool | None = None
    acessibilidade: Annotated[str, Field(max_length=100)] | None = None
    ambiente: Literal["aberto", "coberto"] | None = None
    preco_maximo: Annotated[Decimal, Field(ge=0, allow_inf_nan=False)] | None = None
    data_desejada: date | None = None
    limite: Annotated[int, Field(ge=1, le=50)] = 10


class EventCandidate(BaseModel):
    """Passeio ou evento candidato retornado pelo Agente de Eventos."""

    model_config = ConfigDict(str_strip_whitespace=True)

    codigo: Annotated[str, Field(min_length=1, max_length=80)]
    nome: Annotated[str, Field(min_length=1, max_length=300)]
    descricao: Annotated[str, Field(min_length=1, max_length=5000)]
    categoria: Annotated[str, Field(max_length=40)]
    regiao_administrativa: Annotated[str, Field(max_length=100)]
    endereco: str | None = None
    horarios: str | None = None
    preco_minimo: Annotated[Decimal, Field(ge=0, allow_inf_nan=False)] | None = None
    preco_maximo: Annotated[Decimal, Field(ge=0, allow_inf_nan=False)] | None = None
    regras_preco: str | None = None
    ambiente: str | None = None
    adequado_criancas: bool | None = None
    acessibilidade: str | None = None
    duracao_estimada_minutos: int | None = None
    fonte_url: str
    verificado_em: date
    tipo: Literal["passeio", "cinema"] = "passeio"
    sessao_data: date | None = None
    sessao_horario: time | None = None
    cinema_nome: str | None = None


class EventsResponse(AgentContract):
    """Resposta padronizada do Agente de Eventos para o Orquestrador."""

    status: Literal["ok", "no_match", "error"]
    total_encontrados: Annotated[int, Field(ge=0)]
    candidatos: list[EventCandidate]
    filtros_aplicados: EventsFilter
    mensagens_aviso: list[str] = Field(default_factory=list)
