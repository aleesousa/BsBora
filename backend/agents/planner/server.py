"""Servidor só do Planejador, para testes manuais sem mexer em backend/main.py.

Rodar na raiz do repositório:
    .venv/bin/python -m uvicorn backend.agents.planner.server:app --reload --port 8001
Documentação interativa em http://127.0.0.1:8001/docs
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
import httpx

from ...errors import AssistantError
from .config import PlannerSettings
from .router import router


def create_app(planner_settings: PlannerSettings | None = None, transport=None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.planner_settings = planner_settings or PlannerSettings.from_env()
        async with httpx.AsyncClient(transport=transport, trust_env=False) as client:
            app.state.client = client
            yield

    app = FastAPI(title="BSBora — Agente Planejador", lifespan=lifespan)

    @app.exception_handler(AssistantError)
    async def assistant_error(request, exc: AssistantError):
        return JSONResponse(status_code=exc.status, content={"detail": exc.message})

    app.include_router(router)
    return app


app = create_app()
