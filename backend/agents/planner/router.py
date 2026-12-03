"""Rotas HTTP do Planejador.

Registradas em backend/main.py. server.py também permite subir somente o
Planejador para testes manuais.
"""

import asyncio
from typing import Annotated

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from .leitura_cartaz import LIMITE_BYTES, CartazRecebido, LeitorCartaz, ler_cartaz_simulado, validar_imagem
from .observability import medir_fase
from .orchestrator import Planner
from .schemas import (
    DetailRequest, Itinerary, JustificationRequest, JustificationResponse, PedidoComCartaz, PlanRequest, PlanResponse,
)

router = APIRouter(prefix="/api/agents/planner", tags=["planejador"])


def criar_planner(request: Request) -> Planner:
    planner_settings = getattr(request.app.state, "planner_settings", None)
    # Reaproveita o httpx.AsyncClient criado no lifespan da API principal, se existir.
    client = getattr(request.app.state, "client", None)
    settings = getattr(request.app.state, "settings", None)
    return Planner.from_settings(client, settings, planner_settings)


def obter_leitor(request: Request) -> LeitorCartaz:
    # backend/main.py registra o OCR real; sem registro (servidor só do Planejador, testes), a leitura é simulada.
    return getattr(request.app.state, "leitor_cartaz", None) or ler_cartaz_simulado


@router.post("/planejar", response_model=PlanResponse)
async def planejar(body: PlanRequest, request: Request, resposta_rapida: bool = False):
    with medir_fase("planejar") as (campos, medicao):
        plano = await criar_planner(request).planejar(body, resposta_rapida=resposta_rapida)
        campos.update(execution_id=plano.execution_id, llm=plano.llm, resposta_rapida=resposta_rapida)
    plano.observability = medicao.resposta()
    return plano


@router.post("/planejar-com-cartaz", response_model=PlanResponse)
async def planejar_com_cartaz(
    request: Request,
    pedido: Annotated[str, Form(description="PlanRequest em JSON, com a pergunta da pessoa.")],
    cartaz: Annotated[UploadFile | None, File(description="Imagem do cartaz (PNG, JPEG ou WebP, até 5 MB).")] = None,
    resposta_rapida: bool = False,
):
    """Pergunta + imagem opcional. Sem imagem, o resultado é o mesmo de /planejar."""
    recebido: CartazRecebido | None = None
    if cartaz is not None:
        # Lê um byte além do limite para recusar arquivos grandes sem carregá-los inteiros.
        conteudo = await cartaz.read(LIMITE_BYTES + 1)
        # Navegadores enviam um campo de arquivo vazio quando nada foi anexado.
        if conteudo or cartaz.filename:
            imagem = validar_imagem(conteudo, cartaz.filename)
            # O OCR é pesado e síncrono: roda fora do event loop, como na rota JSON.
            leitura = await asyncio.to_thread(obter_leitor(request), conteudo, imagem.mime)
            recebido = CartazRecebido(imagem=imagem, leitura=leitura)

    # Com cartaz, a origem pode faltar (o Planejador pede depois); sem cartaz, vale o contrato de /planejar.
    try:
        body = (PedidoComCartaz if recebido else PlanRequest).model_validate_json(pedido)
    except ValidationError as erro:
        raise RequestValidationError(erro.errors(include_url=False, include_context=False)) from erro

    planner = criar_planner(request)
    with medir_fase("planejar_com_cartaz" if recebido else "planejar") as (campos, medicao):
        plano = await (planner.planejar_com_cartaz(body, recebido) if recebido
                       else planner.planejar(body, resposta_rapida=resposta_rapida))
        campos.update(execution_id=plano.execution_id, llm=plano.llm)
    plano.observability = medicao.resposta()
    if recebido is not None and recebido.leitura.fonte == "simulada":
        plano.avisos.append("A leitura do cartaz é simulada nesta versão; os campos não vieram da imagem enviada.")
    return plano


@router.post("/justificar", response_model=JustificationResponse)
async def justificar(body: JustificationRequest, request: Request):
    with medir_fase("justificar") as (campos, medicao):
        campos["execution_id"] = body.execution_id
        resposta = await criar_planner(request).justificar(body)
        campos["motivos_gerados"] = len(resposta.motivos)
    resposta.observability = medicao.resposta()
    return resposta


@router.post("/detalhar", response_model=Itinerary)
async def detalhar(body: DetailRequest, request: Request):
    with medir_fase("detalhar") as (campos, medicao):
        roteiro = await criar_planner(request).detalhar(body)
        campos.update(execution_id=roteiro.execution_id, llm=roteiro.llm)
    roteiro.observability = medicao.resposta()
    return roteiro
