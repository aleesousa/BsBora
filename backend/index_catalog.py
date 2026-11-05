"""Gera embeddings do catálogo atual e sincroniza o índice derivado no Supabase."""

import argparse
import asyncio
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile

import httpx

from .errors import AssistantError
from .embedding_profile import INPUT_VERSION, document_input, query_input, model_digest
from .config import ROOT, Settings
from .embeddings import EmbeddingError, embed_texts, validate_vectors
from .search_documents import SearchDocument, export_documents, write_export


MIGRATION = ROOT / "supabase/migrations/20261105000100_criar_indice_passeios.sql"
VECTOR_FILE = Path("dados/busca/vetores.json")
SQL_FILE = Path("dados/busca/aplicar_indice.sql")
PROFILE_FIELDS = ("content_hash", "processing_version", "embedding_model", "embedding_model_digest",
                  "embedding_input_version", "embedding_input_hash", "embedding_dimensions")


class IndexingError(Exception):
    pass


def write_headers(secret_key: str) -> dict:
    if not re.fullmatch(r"sb_secret_[A-Za-z0-9_-]+", secret_key):
        raise IndexingError("Configure SUPABASE_SECRET_KEY no backend/.env com uma chave Secret de servidor.")
    return {"apikey": secret_key}


async def supabase_json(settings: Settings, client: httpx.AsyncClient, secret_key: str,
                        method: str, path: str, **kwargs):
    try:
        response = await client.request(method, f"{settings.supabase_url}/rest/v1/{path}",
                                        headers=write_headers(secret_key), timeout=60, **kwargs)
    except httpx.HTTPError as exc:
        raise IndexingError("Falha de conexão com o Supabase durante a indexação. Execute novamente.") from exc
    if response.status_code == 404:
        raise IndexingError("A estrutura do índice não está disponível. Aplique a migração 20261105000100 no SQL Editor.")
    if response.status_code in {401, 403}:
        raise IndexingError("O Supabase recusou a credencial de escrita. Confira SUPABASE_SECRET_KEY e as permissões.")
    if not response.is_success:
        raise IndexingError(f"O Supabase recusou a operação do índice (HTTP {response.status_code}). "
                            "Confira a migração e regenere se o catálogo mudou.")
    try:
        return response.json()
    except ValueError as exc:
        raise IndexingError("O Supabase retornou uma resposta inválida para a indexação.") from exc


async def load_index(settings: Settings, client: httpx.AsyncClient, secret_key: str) -> list[dict]:
    rows = []
    seen = set()
    while True:
        page = await supabase_json(settings, client, secret_key, "GET", "passeios_busca", params={
            "select": "*", "catalog_table": f"eq.{settings.catalog_table}",
            "order": "document_id.asc", "limit": 100, "offset": len(rows),
        })
        if not isinstance(page, list) or any(not isinstance(row, dict) for row in page):
            raise IndexingError("O Supabase retornou um índice inválido.")
        if not page:
            return rows
        for row in page:
            identity = row.get("document_id")
            if not isinstance(identity, str) or identity in seen:
                raise IndexingError("Paginação do índice sem avanço ou com documentos duplicados.")
            seen.add(identity)
        rows.extend(page)


def stored_vector(row: dict) -> list[float]:
    vector = row.get("embedding")
    if isinstance(vector, str):
        try:
            vector = json.loads(vector)
        except ValueError as exc:
            raise EmbeddingError("Vetor armazenado inválido.") from exc
    return validate_vectors([vector], 1, 768)[0]


async def prepare_index(settings: Settings, client: httpx.AsyncClient, previous: list[dict], batch_size: int) -> dict:
    settings.validate()
    if settings.enabled_tables != (settings.catalog_table,) or settings.catalog_table == "sessoes_cinema":
        raise IndexingError("O índice vetorial aceita uma tabela de passeios por execução. Sessões usam consulta textual direta.")
    if settings.catalog_source != "supabase" or not settings.catalog_configured:
        raise IndexingError("A indexação exige CATALOG_SOURCE=supabase e a conexão pública configurada.")
    if settings.ollama_embedding_model != "embeddinggemma:300m" or settings.ollama_embedding_dimensions != 768:
        raise IndexingError("Este índice usa embeddinggemma:300m com 768 dimensões. Outro perfil exige uma nova migração.")
    if not 1 <= batch_size <= 32:
        raise ValueError("O lote deve conter entre 1 e 32 documentos.")
    snapshot = await export_documents(settings, client)
    documents = [SearchDocument.model_validate(doc) for doc in snapshot["documents"]]
    digest = await model_digest(settings, client)
    by_id = {row["document_id"]: row for row in previous if isinstance(row, dict) and "document_id" in row}
    rows, pending = [], []
    for document in documents:
        input_text = document_input(document)
        row = document.model_dump(mode="json", exclude={"catalog_source"})
        row.update(embedding_model=settings.ollama_embedding_model, embedding_model_digest=digest,
                   embedding_dimensions=768, embedding_input_version=INPUT_VERSION,
                   embedding_input_hash=hashlib.sha256(input_text.encode("utf-8")).hexdigest())
        old = by_id.get(document.document_id)
        if old and all(old.get(field) == row[field] for field in PROFILE_FIELDS):
            try:
                row["embedding"] = stored_vector(old)
            except EmbeddingError:
                pass  # Vetor inválido deve ser refeito, mesmo com o mesmo hash.
        if "embedding" not in row:
            pending.append((row, input_text))
        rows.append(row)

    for start in range(0, len(pending), batch_size):
        batch = pending[start:start + batch_size]
        try:
            vectors = await embed_texts([entry[1] for entry in batch], settings, client)
        except EmbeddingError as exc:
            codes = ", ".join(entry[0]["codigo"] for entry in batch)
            raise IndexingError(f"Falha no lote [{codes}]: {exc}") from exc
        for (row, _), vector in zip(batch, vectors, strict=True):
            row["embedding"] = vector
    if await model_digest(settings, client) != digest:
        raise IndexingError("O modelo mudou durante a geração. Execute novamente para manter um único perfil.")
    return {
        "catalog_table": settings.catalog_table, "document_count": len(rows),
        "generated": len(pending), "reused": len(rows) - len(pending), "documents": rows,
    }


def sql_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def prepare_artifacts(payload: dict, vector_file: Path, sql_file: Path):
    write_export(vector_file, payload)
    documents_json = json.dumps(payload["documents"], ensure_ascii=False, allow_nan=False)
    sql = ("-- Gerado por backend.index_catalog. Aplicar no SQL Editor do mesmo projeto do catálogo.\n"
           "set standard_conforming_strings = on;\n" + MIGRATION.read_text(encoding="utf-8") +
           "\nbegin;\nselect public.sincronizar_passeios_busca(" + sql_literal(payload["catalog_table"]) +
           ", " + sql_literal(documents_json) + "::jsonb);\ncommit;\n")
    # Mesmo padrão de gravação atômica usado para o JSON.
    sql_file.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=sql_file.parent, delete=False) as file:
            temporary = Path(file.name)
            file.write(sql)
        temporary.replace(sql_file)
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


async def save_index(payload: dict, settings: Settings, client: httpx.AsyncClient, secret_key: str) -> dict:
    result = await supabase_json(settings, client, secret_key, "POST", "rpc/sincronizar_passeios_busca",
                                 json={"p_catalog_table": settings.catalog_table, "p_documents": payload["documents"]})
    if (not isinstance(result, dict) or type(result.get("stored")) is not int
            or result["stored"] != len(payload["documents"])):
        raise IndexingError("A gravação não confirmou a quantidade esperada de documentos. Confira o índice.")
    stored = {row["document_id"]: row for row in await load_index(settings, client, secret_key)}
    if len(stored) != len(payload["documents"]):
        raise IndexingError("A leitura após a gravação divergiu do catálogo. Execute novamente.")
    for row in payload["documents"]:
        saved = stored.get(row["document_id"])
        if not saved or any(saved.get(field) != row[field] for field in PROFILE_FIELDS):
            raise IndexingError("O perfil ou hash armazenado divergiu da indexação. Execute novamente.")
        vector = stored_vector(saved)
        if not all(math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-7) for a, b in zip(row["embedding"], vector, strict=True)):
            raise IndexingError("O vetor lido após a gravação divergiu do vetor gerado.")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="Gera e armazena vetores dos passeios publicados.")
    parser.add_argument("--prepare-only", action="store_true", help="Gera JSON e SQL locais, sem escrever no Supabase.")
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--vectors", type=Path, default=VECTOR_FILE)
    parser.add_argument("--sql", type=Path, default=SQL_FILE)
    args = parser.parse_args(argv)

    async def run():
        settings = Settings.from_env()
        secret_key = os.getenv("SUPABASE_SECRET_KEY", "").strip()
        async with httpx.AsyncClient(trust_env=False) as client:
            if args.prepare_only:
                cached = json.loads(args.vectors.read_text(encoding="utf-8")) if args.vectors.exists() else {}
                previous = cached.get("documents", []) if isinstance(cached, dict) else []
                if not isinstance(previous, list):
                    raise IndexingError("Cache local de vetores inválido. Remova o arquivo ou escolha outro --vectors.")
            else:
                write_headers(secret_key)
                previous = await load_index(settings, client, secret_key)
            payload = await prepare_index(settings, client, previous, args.batch_size)
            prepare_artifacts(payload, args.vectors, args.sql)
            if args.prepare_only:
                return {"status": "prepared", "stored": False, **{k: v for k, v in payload.items() if k != "documents"}}
            result = await save_index(payload, settings, client, secret_key)
            return {"status": "stored_and_verified", **result,
                    "generated": payload["generated"], "reused": payload["reused"]}

    try:
        result = asyncio.run(run())
    except (IndexingError, EmbeddingError, ValueError, OSError, AssistantError) as exc:
        detail = exc.message if isinstance(exc, AssistantError) else str(exc)
        print(f"Falha na indexação: {detail}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
