"""Mantém o índice atualizado enquanto o backend e o Ollama estão em execução."""

import asyncio
import logging

import httpx

from .config import Settings
from .index_catalog import load_index, prepare_index, save_index


logger = logging.getLogger("uvicorn.error")


async def sync_once(settings: Settings, client: httpx.AsyncClient, secret_key: str) -> dict:
    previous = await load_index(settings, client, secret_key)
    payload = await prepare_index(settings, client, previous, batch_size=8)
    current_ids = {row["document_id"] for row in previous}
    expected_ids = {row["document_id"] for row in payload["documents"]}
    # Sem alterações, não grava no banco nem cria arquivos locais.
    if payload["generated"] == 0 and current_ids == expected_ids:
        return {"status": "unchanged", "stored": len(previous)}
    result = await save_index(payload, settings, client, secret_key)
    return {"status": "stored_and_verified", **result,
            "generated": payload["generated"], "reused": payload["reused"]}


async def watch_catalog(settings: Settings, client: httpx.AsyncClient, secret_key: str):
    """Executa uma sincronização por vez, inclusive ao iniciar; falhas têm nova tentativa."""
    logger.info("Indexação automática ativa: verificação a cada %s segundos.",
                settings.auto_index_interval_seconds)
    while True:
        try:
            result = await sync_once(settings, client, secret_key)
            if result["status"] == "stored_and_verified":
                logger.info("Índice atualizado e verificado: %s passeios, %s vetores gerados.",
                            result["stored"], result["generated"])
        except Exception as exc:
            # Não inclui respostas HTTP, dados de passeios ou credenciais nos logs.
            logger.warning("Falha na indexação automática (%s). Nova tentativa em %s segundos; "
                           "confira Supabase, Ollama e as configurações do índice.",
                           type(exc).__name__, settings.auto_index_interval_seconds)
        await asyncio.sleep(settings.auto_index_interval_seconds)
