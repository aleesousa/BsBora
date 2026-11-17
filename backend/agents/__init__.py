"""Módulo de Agentes Especializados do BSBora (Semana 4)."""

from .contracts import (
    EventCandidate,
    EventsFilter,
    EventsResponse,
)
from .events import CINEMA_REGIONS, EventsAgent, get_cinema_regions

__all__ = [
    "CINEMA_REGIONS",
    "EventCandidate",
    "EventsAgent",
    "EventsFilter",
    "EventsResponse",
    "get_cinema_regions",
]
