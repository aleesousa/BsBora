"""Rotas HTTP do Planejador.

Registradas em backend/main.py. server.py também permite subir somente o
Planejador para testes manuais.
"""

from fastapi import APIRouter, Request

from .observability import medir_fase
from .orchestrator import Planner
from .schemas import DetailRequest, Itinerary, PlanRequest, PlanResponse

router = APIRouter(prefix="/api/agents/planner", tags=["planejador"])


def criar_planner(request: Request) -> Planner:
    planner_settings = getattr(request.app.state, "planner_settings", None)
    # Reaproveita o httpx.AsyncClient criado no lifespan da API principal, se existir.
    client = getattr(request.app.state, "client", None)
    settings = getattr(request.app.state, "settings", None)
    return Planner.from_settings(client, settings, planner_settings)


@router.post("/planejar", response_model=PlanResponse)
async def planejar(body: PlanRequest, request: Request):
    with medir_fase("planejar") as (campos, medicao):
        plano = await criar_planner(request).planejar(body)
        campos.update(execution_id=plano.execution_id, llm=plano.llm)
    plano.observability = medicao.resposta()
    return plano


@router.post("/detalhar", response_model=Itinerary)
async def detalhar(body: DetailRequest, request: Request):
    with medir_fase("detalhar") as (campos, medicao):
        roteiro = await criar_planner(request).detalhar(body)
        campos.update(execution_id=roteiro.execution_id, llm=roteiro.llm)
    roteiro.observability = medicao.resposta()
    return roteiro
