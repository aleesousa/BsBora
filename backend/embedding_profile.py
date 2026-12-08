import re

import httpx

from .config import Settings
from .embeddings import EmbeddingError
from .search_documents import SearchDocument

INPUT_VERSION = "embeddinggemma-retrieval-v1"


def document_input(document: SearchDocument) -> str:
    return f"title: {document.title} | text: {document.content}"


def query_input(query: str) -> str:
    if not query.strip():
        raise ValueError("A consulta de busca não pode estar vazia.")
    return f"task: search result | query: {query.strip()}"


async def model_digest(settings: Settings, client: httpx.AsyncClient) -> str:
    settings.validate_embeddings_endpoint()
    try:
        response = await client.get(
            f"{settings.embeddings_base_url}/api/tags",
            headers=settings.embeddings_headers,
            timeout=12,
            follow_redirects=False,
        )
        response.raise_for_status()
        data = response.json()
        models = data.get("models", []) if isinstance(data, dict) else []
        for model in models:
            if isinstance(model, dict) and model.get("name") == settings.ollama_embedding_model:
                digest = model.get("digest", "")
                if isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest):
                    return digest
    except httpx.HTTPStatusError as exc:
        raise EmbeddingError(f"O Ollama falhou ao consultar /api/tags (HTTP {exc.response.status_code}).") from exc
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, TypeError) as exc:
        raise EmbeddingError("Não foi possível identificar a versão do modelo de embeddings no Ollama.") from exc
    raise EmbeddingError("Modelo de embeddings não encontrado com digest válido. Confira ollama list.")


