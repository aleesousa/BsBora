"""Módulo de Agentes Especializados do BSBora (Semana 4)."""

from .contracts import (
    EventCandidate,
    EventsFilter,
    EventsResponse,
    FinancialCost,
    FinancialCostBreakdown,
    FinancialRequest,
    FinancialResponse,
    FinancialRevisionConstraints,
    PosterExtraction,
    PosterReadRequest,
    StoreCheckRequest,
    StoreCheckResponse,
    WeatherForecast,
)
from .events import CINEMA_REGIONS, EventsAgent, get_cinema_regions
from .financial import FinancialAgent
from .poster_reader import (
    extrair_horario_minimo_pergunta,
    extract_poster_fields,
    read_poster,
    selecionar_sessoes_compativeis,
)
from .stores import (
    StoresTool,
    consultar_lojas_comercio,
    gerar_links_google_maps,
    verificar_funcionamento,
)
from .weather import (
    RA_COORDINATES,
    get_ra_coordinates,
    get_weather_forecast,
)

__all__ = [
    "CINEMA_REGIONS",
    "EventCandidate",
    "EventsAgent",
    "EventsFilter",
    "EventsResponse",
    "FinancialAgent",
    "FinancialCost",
    "FinancialCostBreakdown",
    "FinancialRequest",
    "FinancialResponse",
    "FinancialRevisionConstraints",
    "PosterExtraction",
    "PosterReadRequest",
    "RA_COORDINATES",
    "StoreCheckRequest",
    "StoreCheckResponse",
    "StoresTool",
    "WeatherForecast",
    "consultar_lojas_comercio",
    "extrair_horario_minimo_pergunta",
    "extract_poster_fields",
    "gerar_links_google_maps",
    "get_cinema_regions",
    "get_ra_coordinates",
    "get_weather_forecast",
    "read_poster",
    "selecionar_sessoes_compativeis",
    "verificar_funcionamento",
]
