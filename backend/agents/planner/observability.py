"""Tempos do Planejador, correlacionados por requisição HTTP."""

import asyncio
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
import json
import logging
from time import perf_counter
from typing import Annotated
from uuid import uuid4

import httpx
from pydantic import Field

from ...contracts import PlannerTimings
from ...errors import AssistantError

logger = logging.getLogger("uvicorn.error")
Milissegundos = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class PlannerObservability(PlannerTimings):
    request_id: str
    total_elapsed_ms: Milissegundos


@dataclass
class MedicaoFase:
    fase: str
    request_id: str
    duracoes: dict[str, float] = field(default_factory=dict)
    model_elapsed_ms: float | None = None

    def papeis(self) -> PlannerTimings:
        return PlannerTimings(
            planejador_elapsed_ms=self.duracoes.get("planejador"),
            eventos_elapsed_ms=self.duracoes.get("eventos"),
            financeiro_elapsed_ms=self.duracoes.get("financeiro"),
        )

    def resposta(self) -> PlannerObservability:
        return PlannerObservability(
            request_id=self.request_id, total_elapsed_ms=self.duracoes["total"],
            **self.papeis().model_dump(),
        )


_contexto: ContextVar[MedicaoFase | None] = ContextVar("planner_request", default=None)


def registrar(evento: str, **campos) -> None:
    atual = _contexto.get()
    if atual is not None:
        agente = campos.get("agente")
        if evento == "planner_ollama":
            atual.model_elapsed_ms = round((atual.model_elapsed_ms or 0) + campos["duracao_ms"], 2)
        if evento == "planner_fase":
            atual.duracoes["total"] = campos["duracao_ms"]
        elif evento == "planner_geracao" or (
            evento in ("planner_agente", "planner_ollama") and agente in ("eventos", "financeiro")
        ):
            atual.duracoes[agente] = round(atual.duracoes.get(agente, 0) + campos["duracao_ms"], 2)
        campos.update(request_id=atual.request_id, fase=atual.fase)
    if logger.isEnabledFor(logging.INFO):
        logger.info("%s", json.dumps({"event": evento, **campos}, ensure_ascii=False))


@contextmanager
def medir(evento: str, **campos):
    inicio = perf_counter()
    situacao = "ok"
    try:
        yield campos
    except asyncio.CancelledError:
        situacao = "cancelado"
        raise
    except (TimeoutError, httpx.TimeoutException):
        situacao = "timeout"
        raise
    except Exception as erro:
        situacao = "falhou"
        campos["erro_tipo"] = type(erro).__name__
        raise
    finally:
        registrar(evento, situacao=situacao, duracao_ms=round((perf_counter() - inicio) * 1000, 2), **campos)


@contextmanager
def medir_fase(fase: str, *, request_id: str | None = None):
    medicao = MedicaoFase(fase, request_id or uuid4().hex)
    token = _contexto.set(medicao)
    try:
        with medir("planner_fase", status_code=500) as campos:
            try:
                yield campos, medicao
            except AssistantError as erro:
                campos["status_code"] = erro.status
                raise
            except asyncio.CancelledError:
                campos["status_code"] = None
                raise
            else:
                campos["status_code"] = 200
    finally:
        _contexto.reset(token)
