"""Rotas HTTP do Planejador.

Registradas em backend/main.py. server.py também permite subir somente o
Planejador para testes manuais.
"""

from fastapi import APIRouter, Request

from .agents import AgentGateway
from .config import PlannerSettings
from .llm import PlannerLLM
from .orchestrator import Planner
from .schemas import DetailRequest, Itinerary, PlanRequest, PlanResponse
from .sessions import store

router = APIRouter(prefix="/api/agents/planner", tags=["planejador"])


def criar_planner(request: Request) -> Planner:
    planner_settings = getattr(request.app.state, "planner_settings", None) or PlannerSettings.from_env()
    # Reaproveita o httpx.AsyncClient criado no lifespan da API principal, se existir.
    client = getattr(request.app.state, "client", None)
    settings = getattr(request.app.state, "settings", None)
    return Planner(AgentGateway(planner_settings, client, settings),
                   PlannerLLM(planner_settings, client, settings), store)


@router.post("/planejar", response_model=PlanResponse)
async def planejar(body: PlanRequest, request: Request):
    return await criar_planner(request).planejar(body)


@router.post("/detalhar", response_model=Itinerary)
async def detalhar(body: DetailRequest, request: Request):
    return await criar_planner(request).detalhar(body)
