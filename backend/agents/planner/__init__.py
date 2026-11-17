"""Agente Planejador (Orquestrador) do BSBora.

Recebe o pedido do usuário, consulta os agentes especialistas, sugere 3 passeios
(fase 1) e monta o roteiro detalhado da opção escolhida (fase 2).
"""

from .agents import AgentGateway
from .config import PlannerSettings
from .llm import PlannerLLM
from .orchestrator import Planner
from .router import router
from .schemas import DetailRequest, Itinerary, PlanRequest, PlanResponse
from .sessions import SessionStore

__all__ = [
    "AgentGateway",
    "DetailRequest",
    "Itinerary",
    "PlanRequest",
    "PlanResponse",
    "Planner",
    "PlannerLLM",
    "PlannerSettings",
    "SessionStore",
    "router",
]
