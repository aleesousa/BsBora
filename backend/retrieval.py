"""Recuperação semântica e inspeção independente: python -m backend.retrieval 'pergunta'."""

import argparse
import asyncio
from dataclasses import replace
import hashlib
import json
import math
import re
import sys
from time import perf_counter
from typing import Literal
import unicodedata

import httpx
from pydantic import BaseModel

from .config import Settings
from .contracts import SearchRequest, Tour
from .embedding_profile import INPUT_VERSION, document_input, model_digest, query_input
from .embeddings import EmbeddingError, embed_texts
from .errors import AssistantError
from .search_documents import PROCESSING_VERSION, SearchDocument, build_document


class SearchMatch(SearchDocument):
    similarity: float


class SearchResult(BaseModel):
    status: Literal["ok", "no_match", "catalog_empty"]
    query: str
    effective_query: str
    catalog_table: str
    model: str
    model_digest: str
    processing_version: str = PROCESSING_VERSION
    input_version: str = INPUT_VERSION
    match_count: int
    min_similarity: float
    published_count: int
    indexed_count: int
    elapsed_ms: float
    matches: list[SearchMatch]


def effective_query(request: SearchRequest) -> str:
    normalized = unicodedata.normalize("NFKD", request.message.casefold())
    normalized = "".join(char for char in normalized if not unicodedata.combining(char))
    reference = re.search(r"\b(esse|essa|desse|dessa|nesse|nessa|dele|dela|la)\b", normalized)
    followup = re.fullmatch(
        r"(?:e )?(?:(?:qual (?:e )?o |qual (?:e )?a |o |a ))?"
        r"(?:endereco|horario|preco|duracao|acessibilidade)(?:\s*[?!.])?", normalized.strip(),
    )
    if reference or followup:
        previous = next((message.content for message in reversed(request.history) if message.role == "user"), None)
        if previous:
            return f"Pergunta atual: {request.message}\nReferência da conversa: {previous[:300]}"
    return request.message


def parse_result(data, request: SearchRequest, query: str, settings: Settings, digest: str, elapsed: float) -> SearchResult:
    invalid = "A busca retornou dados inconsistentes. Tente novamente mais tarde."
    if not isinstance(data, dict):
        raise AssistantError(502, invalid)
    published, indexed, matches = data.get("published_count"), data.get("indexed_count"), data.get("matches")
    if (type(published) is not int or type(indexed) is not int or published < 0 or not 0 <= indexed <= published
            or not isinstance(matches, list) or len(matches) > settings.retrieval_match_count):
        raise AssistantError(502, invalid)
    if data.get("status") == "index_not_ready" and indexed < published and not matches:
        raise AssistantError(503, "A busca do catálogo está sendo atualizada. Tente novamente mais tarde.")
    if ((data.get("status") == "catalog_empty" and (published != 0 or indexed != 0 or matches))
            or (data.get("status") == "ok" and (published == 0 or published != indexed))
            or data.get("status") not in {"catalog_empty", "ok"}):
        raise AssistantError(502, invalid)
    parsed, seen = [], set()
    last_similarity = 1.0
    try:
        for row in matches:
            score = row["similarity"]
            if (type(score) not in {int, float} or not math.isfinite(score)
                    or not settings.retrieval_min_similarity <= score <= last_similarity):
                raise ValueError("Pontuação incompatível com o limiar ou a ordenação.")
            tour = Tour.model_validate(row["metadata"])
            document = build_document(tour, settings)
            expected = document.model_dump(exclude={"catalog_source"})
            if any(row.get(key) != value for key, value in expected.items()):
                raise ValueError("Documento divergente do catálogo.")
            profile = {"embedding_model": settings.ollama_embedding_model, "embedding_model_digest": digest,
                       "embedding_dimensions": 768, "embedding_input_version": INPUT_VERSION,
                       "embedding_input_hash": hashlib.sha256(document_input(document).encode("utf-8")).hexdigest()}
            if any(row.get(key) != value for key, value in profile.items()) or document.document_id in seen:
                raise ValueError("Perfil divergente ou documento repetido.")
            seen.add(document.document_id)
            parsed.append(SearchMatch(**document.model_dump(), similarity=score))
            last_similarity = score
    except (KeyError, TypeError, ValueError) as exc:
        raise AssistantError(502, invalid) from exc
    status = "catalog_empty" if data["status"] == "catalog_empty" else ("ok" if parsed else "no_match")
    return SearchResult(status=status, query=request.message, effective_query=query, catalog_table=settings.catalog_table,
                        model=settings.ollama_embedding_model, model_digest=digest,
                        match_count=settings.retrieval_match_count, min_similarity=settings.retrieval_min_similarity,
                        published_count=published, indexed_count=indexed, elapsed_ms=round(elapsed * 1000, 2), matches=parsed)


async def search(request: SearchRequest, settings: Settings, client: httpx.AsyncClient) -> SearchResult:
    settings.validate()
    if settings.catalog_source != "supabase" or not settings.catalog_configured:
        raise AssistantError(503, "A busca vetorial exige o catálogo Supabase configurado.")
    if settings.ollama_embedding_model != "embeddinggemma:300m" or settings.ollama_embedding_dimensions != 768:
        raise AssistantError(503, "O modelo de busca está incompatível com o índice do catálogo.")
    start = perf_counter()
    query = effective_query(request)
    try:
        digest = await model_digest(settings, client)
        vector = (await embed_texts([query_input(query)], settings, client))[0]
        if await model_digest(settings, client) != digest:
            raise EmbeddingError("Modelo alterado durante a consulta.")
    except EmbeddingError as exc:
        raise AssistantError(503, "Não foi possível preparar a busca no modelo local. Tente novamente.") from exc
    try:
        response = await client.post(f"{settings.supabase_url}/rest/v1/rpc/buscar_passeios", json={
            "p_catalog_table": settings.catalog_table, "p_query_embedding": vector,
            "p_model": settings.ollama_embedding_model, "p_model_digest": digest,
            "p_processing_version": PROCESSING_VERSION, "p_input_version": INPUT_VERSION,
            "p_match_count": settings.retrieval_match_count, "p_min_similarity": settings.retrieval_min_similarity,
        }, headers={"apikey": settings.supabase_publishable_key}, timeout=12)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise AssistantError(503, "Não foi possível consultar a busca do catálogo. Tente novamente mais tarde.") from exc
    try:
        data = response.json()
    except ValueError as exc:
        raise AssistantError(502, "A busca retornou uma resposta inválida. Tente novamente mais tarde.") from exc
    return parse_result(data, request, query, settings, digest, perf_counter() - start)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Inspeciona evidências e pontuações sem chamar o Qwen.")
    parser.add_argument("message")
    parser.add_argument("--min-similarity", type=float)
    parser.add_argument("--match-count", type=int)
    args = parser.parse_args(argv)

    async def run():
        settings = Settings.from_env()
        overrides = {}
        if args.min_similarity is not None:
            overrides["retrieval_min_similarity"] = args.min_similarity
        if args.match_count is not None:
            overrides["retrieval_match_count"] = args.match_count
        settings = replace(settings, **overrides)
        async with httpx.AsyncClient(trust_env=False) as client:
            return await search(SearchRequest(message=args.message), settings, client)

    try:
        result = asyncio.run(run())
    except (AssistantError, ValueError) as exc:
        detail = exc.message if isinstance(exc, AssistantError) else str(exc)
        print(f"Falha na recuperação: {detail}\nConfira o Ollama, a migração 20261105000200 e a atualização do índice.", file=sys.stderr)
        return 1
    print(result.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
