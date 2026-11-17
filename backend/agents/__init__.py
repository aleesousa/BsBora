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
    WeatherForecast,
)
from .events import CINEMA_REGIONS, EventsAgent, get_cinema_regions
from .financial import FinancialAgent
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
    "RA_COORDINATES",
    "WeatherForecast",
    "get_cinema_regions",
    "get_ra_coordinates",
    "get_weather_forecast",
]
