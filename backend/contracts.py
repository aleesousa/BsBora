from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, model_validator

Text = Annotated[str, Field(min_length=1, max_length=1000, strict=True)]
Period = Literal["manha", "tarde", "noite"]


def today_local():
    return datetime.now(ZoneInfo("America/Sao_Paulo")).date()


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Message(Contract):
    role: Literal["user", "assistant"]
    content: Annotated[str, Field(min_length=1, max_length=6000)]


class Slot(Contract):
    date: date
    period: Period


class Context(Contract):
    month: Annotated[str, Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]
    participants: Annotated[int, Field(ge=1, le=20, strict=True)]
    available_centavos: Annotated[int, Field(ge=0, le=100000000, strict=True)]
    origin: Annotated[str, Field(min_length=1, max_length=100)]
    interests: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=6)
    children: bool = False
    free_dates: list[date] = Field(default_factory=list, max_length=31)
    occupied_slots: list[Slot] = Field(default_factory=list, max_length=93)

    @model_validator(mode="after")
    def valid_dates(self):
        if any(d < today_local() or d.strftime("%Y-%m") != self.month for d in self.free_dates):
            raise ValueError("As datas livres devem pertencer ao mês escolhido e não estar no passado.")
        if any(s.date.strftime("%Y-%m") != self.month for s in self.occupied_slots):
            raise ValueError("Os períodos ocupados devem pertencer ao mês escolhido.")
        return self


class ChatRequest(Contract):
    message: Text
    history: list[Message] = Field(default_factory=list, max_length=12)
    catalog_source: Literal["supabase", "demo"]
    catalog_table: Literal["passeios", "passeios_catalogo"] = "passeios"
    context: Context


class SearchRequest(Contract):
    message: Text
    history: list[Message] = Field(default_factory=list, max_length=12)


class Tour(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    codigo: Annotated[str, Field(min_length=1, max_length=80)]
    nome: Annotated[str, Field(min_length=1, max_length=300)]
    descricao: Annotated[str, Field(min_length=1, max_length=5000)]
    categoria: Annotated[str, Field(max_length=40)]
    regiao_administrativa: Annotated[str, Field(max_length=100)]
    endereco: str | None = None
    ambiente: str | None = None
    adequado_criancas: bool | None = None
    acessibilidade: str | None = None
    horarios: str | None = None
    preco_minimo: Annotated[Decimal, Field(ge=0, allow_inf_nan=False)] | None = None
    preco_maximo: Annotated[Decimal, Field(ge=0, allow_inf_nan=False)] | None = None
    regras_preco: str | None = None
    duracao_estimada_minutos: int | None = None
    fonte_url: str
    verificado_em: date
    publicado: bool


class DraftStep(Contract):
    codigo: Annotated[str, Field(min_length=1, max_length=80)]
    date: date
    period: Period
    motivo: Annotated[str, Field(min_length=1, max_length=600)]


class Draft(Contract):
    message: Annotated[str, Field(min_length=1, max_length=4000)]
    itinerary: list[DraftStep] = Field(max_length=6)


class ItineraryStep(DraftStep):
    nome: str
    regiao_administrativa: str
    endereco: str | None
    horarios: str | None
    duracao_estimada_minutos: int | None
    entrada_grupo_centavos: int
    regras_preco: str | None
    fonte_url: str
    verificado_em: date


class ChatResponse(Contract):
    message: str
    itinerary: list[ItineraryStep] = Field(default_factory=list)
    total_entradas_centavos: int = 0
    warnings: list[str] = Field(default_factory=list)
    catalog_source: Literal["supabase", "demo"]
