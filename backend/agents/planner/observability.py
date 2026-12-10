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

from fastapi import FastAPI, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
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
    inicio: float = field(default_factory=perf_counter)
    duracoes: dict[str, float] = field(default_factory=dict)
    model_elapsed_ms: float | None = None
    avaliacao_custo_ms: float | None = None
    avaliacao_custo_completo_ms: float | None = None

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
        if evento in ("planner_ollama", "planner_deepseek"):
            atual.model_elapsed_ms = round((atual.model_elapsed_ms or 0) + campos["duracao_ms"], 2)
        if evento == "planner_fase":
            atual.duracoes["total"] = campos["duracao_ms"]
            if atual.avaliacao_custo_ms is not None:
                campos.update(primeira_avaliacao_custo_ms=atual.avaliacao_custo_ms,
                              primeira_avaliacao_custo_completo_ms=atual.avaliacao_custo_completo_ms)
        elif evento == "planner_geracao" or (
            evento in ("planner_agente", "planner_ollama", "planner_deepseek") and agente in ("eventos", "financeiro")
        ):
            atual.duracoes[agente] = round(atual.duracoes.get(agente, 0) + campos["duracao_ms"], 2)
        campos.update(request_id=atual.request_id, fase=atual.fase)
    if logger.isEnabledFor(logging.INFO):
        logger.info("%s", json.dumps({"event": evento, **campos}, ensure_ascii=False))


def registrar_avaliacao_custo(completa: bool) -> None:
    atual = _contexto.get()
    if atual is not None:
        instante_ms = round((perf_counter() - atual.inicio) * 1000, 2)
        if atual.avaliacao_custo_ms is None:
            atual.avaliacao_custo_ms = instante_ms
        if completa and atual.avaliacao_custo_completo_ms is None:
            atual.avaliacao_custo_completo_ms = instante_ms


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


CABECALHO_REQUEST_ID = "X-Request-ID"


def novo_request_id(request: Request, response: Response) -> str:
    """Dependência das rotas do Planejador: um request_id por requisição, criado antes de tudo.

    Fica em request.state para os tratadores de erro e no cabeçalho X-Request-ID das
    respostas de sucesso; o mesmo valor vai para os logs via medir_fase.
    """
    request_id = uuid4().hex
    request.state.request_id = request_id
    response.headers[CABECALHO_REQUEST_ID] = request_id
    return request_id


def _com_request_id(request: Request, status: int, conteudo: dict) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    if request_id is None:
        return JSONResponse(status_code=status, content=conteudo)
    return JSONResponse(status_code=status, content={**conteudo, "request_id": request_id},
                        headers={CABECALHO_REQUEST_ID: request_id})


def registrar_tratadores_de_erro(app: FastAPI) -> None:
    """Respostas de erro com o request_id do log, para ligar o que a pessoa vê ao registro.

    Rotas sem request_id (como o chat) continuam com as respostas de antes.
    """
    @app.exception_handler(AssistantError)
    async def erro_tratado(request: Request, erro: AssistantError):
        return _com_request_id(request, erro.status, {"detail": erro.message})

    @app.exception_handler(RequestValidationError)
    async def pedido_invalido(request: Request, erro: RequestValidationError):
        return _com_request_id(request, 422, {"detail": jsonable_encoder(erro.errors())})

    @app.exception_handler(Exception)
    async def erro_interno(request: Request, erro: Exception):
        if getattr(request.state, "request_id", None) is None:
            return PlainTextResponse("Internal Server Error", status_code=500)
        # A mensagem do erro fica fora da resposta: pode conter dados internos.
        return _com_request_id(request, 500, {"detail": "Erro interno ao planejar. Tente novamente."})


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
            except RequestValidationError:
                # Pedido malformado: o FastAPI responde 422, e o log precisa dizer o mesmo.
                campos["status_code"] = 422
                raise
            except asyncio.CancelledError:
                campos["status_code"] = None
                raise
            else:
                campos["status_code"] = 200
    finally:
        _contexto.reset(token)
