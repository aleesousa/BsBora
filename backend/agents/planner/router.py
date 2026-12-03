"""Rotas HTTP do Planejador.

Registradas em backend/main.py. server.py também permite subir somente o
Planejador para testes manuais.
"""

import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from .leitura_cartaz import (
    LIMITE_BYTES, CartazRecebido, LeitorCartaz, ler_cartaz_simulado, status_dos_campos, validar_imagem,
)
from .observability import medir, medir_fase, novo_request_id
from .orchestrator import Planner
from .schemas import (
    DetailRequest, Itinerary, JustificationRequest, JustificationResponse, PedidoComCartaz, PlanRequest, PlanResponse,
)

# Toda rota recebe um request_id antes de validar o corpo: ele aparece no log, na resposta
# (inclusive de erro) e no cabeçalho X-Request-ID.
router = APIRouter(prefix="/api/agents/planner", tags=["planejador"], dependencies=[Depends(novo_request_id)])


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
    with medir_fase("planejar", request_id=request.state.request_id) as (campos, medicao):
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
    # Lê um byte além do limite para recusar arquivos grandes sem carregá-los inteiros.
    conteudo = await cartaz.read(LIMITE_BYTES + 1) if cartaz is not None else b""
    # Navegadores enviam um campo de arquivo vazio quando nada foi anexado.
    tem_cartaz = cartaz is not None and bool(conteudo or cartaz.filename)

    # A medição começa antes da validação e do OCR: imagem inválida, falha de leitura
    # e pedido malformado também ficam no log, com request_id, duração e status.
    with medir_fase("planejar_com_cartaz" if tem_cartaz else "planejar",
                    request_id=request.state.request_id) as (campos, medicao):
        recebido: CartazRecebido | None = None
        if tem_cartaz:
            with medir("planner_cartaz", rota="multipart") as info:
                imagem = validar_imagem(conteudo, cartaz.filename)
                info.update(mime=imagem.mime, tamanho_bytes=imagem.tamanho_bytes)
                # O OCR é pesado e síncrono: roda fora do event loop, como na rota JSON.
                leitura = await asyncio.to_thread(obter_leitor(request), conteudo, imagem.mime)
                info.update(fonte=leitura.fonte, campos=status_dos_campos(leitura))
            recebido = CartazRecebido(imagem=imagem, leitura=leitura)

        # Com cartaz, a origem pode faltar (o Planejador pede depois); sem cartaz, vale o contrato de /planejar.
        try:
            body = (PedidoComCartaz if recebido else PlanRequest).model_validate_json(pedido)
        except ValidationError as erro:
            raise RequestValidationError(erro.errors(include_url=False, include_context=False)) from erro

        planner = criar_planner(request)
        plano = await (planner.planejar_com_cartaz(body, recebido) if recebido
                       else planner.planejar(body, resposta_rapida=resposta_rapida))
        campos.update(execution_id=plano.execution_id, llm=plano.llm)
    plano.observability = medicao.resposta()
    if recebido is not None and recebido.leitura.fonte == "simulada":
        plano.avisos.append("A leitura do cartaz é simulada nesta versão; os campos não vieram da imagem enviada.")
    return plano


@router.post("/justificar", response_model=JustificationResponse)
async def justificar(body: JustificationRequest, request: Request):
    with medir_fase("justificar", request_id=request.state.request_id) as (campos, medicao):
        campos["execution_id"] = body.execution_id
        resposta = await criar_planner(request).justificar(body)
        campos["motivos_gerados"] = len(resposta.motivos)
    resposta.observability = medicao.resposta()
    return resposta


@router.post("/detalhar", response_model=Itinerary)
async def detalhar(body: DetailRequest, request: Request):
    with medir_fase("detalhar", request_id=request.state.request_id) as (campos, medicao):
        roteiro = await criar_planner(request).detalhar(body)
        campos.update(execution_id=roteiro.execution_id, llm=roteiro.llm)
    roteiro.observability = medicao.resposta()
    return roteiro
