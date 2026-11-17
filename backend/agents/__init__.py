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
)
from .events import CINEMA_REGIONS, EventsAgent, get_cinema_regions
from .financial import FinancialAgent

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
    "get_cinema_regions",
]
