"""Servidor só do Planejador, para testes manuais sem mexer em backend/main.py.

Rodar na raiz do repositório:
    .venv/bin/python -m uvicorn backend.agents.planner.server:app --reload --port 8001
Documentação interativa em http://127.0.0.1:8001/docs
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
import httpx

from .config import PlannerSettings
from .observability import registrar_tratadores_de_erro
from .router import router


def create_app(planner_settings: PlannerSettings | None = None, transport=None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.planner_settings = planner_settings or PlannerSettings.from_env()
        async with httpx.AsyncClient(transport=transport, trust_env=False) as client:
            app.state.client = client
            yield

    app = FastAPI(title="BSBora — Agente Planejador", lifespan=lifespan)

    # Erros com o request_id do log (X-Request-ID e campo request_id no corpo).
    registrar_tratadores_de_erro(app)
    app.include_router(router)
    return app


app = create_app()
