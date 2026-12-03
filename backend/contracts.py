from datetime import date, datetime, time
from decimal import Decimal
import math
from typing import Annotated, Literal
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Text = Annotated[str, Field(min_length=1, max_length=1000, strict=True)]
Period = Literal["manha", "tarde", "noite"]
CatalogTable = Literal["passeios", "passeios_catalogo", "sessoes_cinema", "eventos_sympla", "eventos_brasilia"]


def today_local():
    return datetime.now(ZoneInfo("America/Sao_Paulo")).date()


def period_for_hour(hour: int) -> Period:
    return "manha" if hour < 12 else "tarde" if hour < 18 else "noite"


DF_LAT_MIN, DF_LAT_MAX = -16.5, -15.3
DF_LON_MIN, DF_LON_MAX = -48.5, -47.1


def validar_coordenadas_df(
    latitude: float | None,
    longitude: float | None,
) -> tuple[float | None, float | None]:
    """Valida se o par (latitude, longitude) é finito e pertence à caixa do DF."""
    if latitude is None or longitude is None:
        return None, None
    try:
        lat = float(latitude)
        lon = float(longitude)
    except (TypeError, ValueError, OverflowError):
        return None, None
    if not (math.isfinite(lat) and math.isfinite(lon)):
        return None, None
    if not (DF_LAT_MIN <= lat <= DF_LAT_MAX and DF_LON_MIN <= lon <= DF_LON_MAX):
        return None, None
    return lat, lon


def validar_url_http(url: str | None) -> str | None:
    """Aceita apenas URLs http:// ou https:// com host válido; retorna None caso contrário."""
    if not url or not isinstance(url, str):
        return None
    limpa = url.strip()
    parsed = urlparse(limpa)
    if parsed.scheme.lower() in {"http", "https"} and parsed.netloc:
        return limpa
    return None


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
    agent_planning: bool = False
    transport: Literal["onibus", "carro", "moto", "uber"] = "onibus"
    catalog_source: Literal["supabase", "demo"]
    catalog_table: CatalogTable = "passeios"
    catalog_tables: list[CatalogTable] | None = Field(default=None, min_length=1, max_length=3)
    context: Context


class SearchRequest(Contract):
    message: Text
    history: list[Message] = Field(default_factory=list, max_length=12)
    preferred_dates: list[date] = Field(default_factory=list, max_length=31)
    requested_dates: list[date] = Field(default_factory=list, max_length=93)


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
    latitude: float | None = None
    longitude: float | None = None

    @field_validator("fonte_url")
    @classmethod
    def _validar_fonte_url(cls, v: str) -> str:
        if validar_url_http(v) is None:
            raise ValueError("fonte_url deve usar esquema http:// ou https:// válido.")
        return v.strip()


class CinemaTour(Tour):
    origem_tabela: Literal["sessoes_cinema"] = "sessoes_cinema"
    cinema_nome: str
    sessao_data: date
    sessao_horario: time

    @property
    def sessao_periodo(self):
        return period_for_hour(self.sessao_horario.hour)

    @property
    def upcoming(self):
        return datetime.combine(self.sessao_data, self.sessao_horario, ZoneInfo("America/Sao_Paulo")) > datetime.now(ZoneInfo("America/Sao_Paulo"))


class EventTour(Tour):
    origem_tabela: Literal["eventos_sympla", "eventos_brasilia"] = "eventos_sympla"
    fonte: str = "sympla"
    data_inicio: date | None = None
    hora_inicio: time | None = None
    data_fim: date | None = None
    hora_fim: time | None = None
    dia_semana: str | None = None
    local_nome: str | None = None
    organizador: str | None = None
    gratuito: bool = False
    imagem_url: str | None = None
    url_evento: str | None = None

    @property
    def upcoming(self) -> bool:
        hoje = today_local()
        if self.data_fim:
            return self.data_fim >= hoje
        if self.data_inicio:
            return self.data_inicio >= hoje
        return True


def parse_tour(row: dict) -> Tour:
    origem = row.get("origem_tabela")
    if origem == "sessoes_cinema":
        return CinemaTour.model_validate(row)
    if origem in ("eventos_sympla", "eventos_brasilia", "eventos_culturais"):
        return EventTour.model_validate(row)
    return Tour.model_validate(row)


class DraftStep(Contract):
    codigo: Annotated[str, Field(min_length=1, max_length=80)]
    date: date
    period: Period
    motivo: Annotated[str, Field(min_length=1, max_length=600)]


class Draft(Contract):
    message: Annotated[str, Field(min_length=1, max_length=4000)]
    itinerary: list[DraftStep] = Field(max_length=6)
    calendar_dates: list[date] = Field(default_factory=list, max_length=93)


class ItineraryStep(DraftStep):
    nome: str
    cinema_nome: str | None = None
    regiao_administrativa: str
    endereco: str | None
    horarios: str | None
    duracao_estimada_minutos: int | None
    entrada_grupo_centavos: int
    regras_preco: str | None
    fonte_url: str
    verificado_em: date


class CinemaReference(Contract):
    codigo: str
    nome: str
    descricao: str
    endereco: str | None
    horarios: str
    preco_inteira_centavos: int | None
    regras_preco: str
    fonte_url: str
    verificado_em: date


class PlaceReference(Contract):
    codigo: str
    nome: str
    descricao: str
    categoria: str
    regiao_administrativa: str
    endereco: str | None
    horarios: str | None
    preco_maximo_centavos: Annotated[int, Field(ge=0)] | None
    regras_preco: str | None
    fonte_url: str
    verificado_em: date
    cinema_nome: str | None = None


class PlannerTimings(Contract):
    planejador_elapsed_ms: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None = None
    eventos_elapsed_ms: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None = None
    financeiro_elapsed_ms: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None = None


class ChatObservability(PlannerTimings):
    request_id: str
    total_elapsed_ms: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    model_called: bool
    model_elapsed_ms: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None = None


class ChatResponse(Contract):
    message: str
    itinerary: list[ItineraryStep] = Field(default_factory=list)
    calendar_dates: list[date] = Field(default_factory=list, max_length=93)
    total_entradas_centavos: int = 0
    cinema_references: list[CinemaReference] = Field(default_factory=list, max_length=10)
    place_references: list[PlaceReference] = Field(default_factory=list, max_length=3)
    warnings: list[str] = Field(default_factory=list)
    catalog_source: Literal["supabase", "demo"]
    schedule_requested: bool = False
    planner_itinerary: bool = False
    required_context_month: Annotated[str, Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")] | None = None
    observability: ChatObservability | None = None
