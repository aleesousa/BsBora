"""Cliente de embeddings e verificação isolada: python -m backend.embeddings."""

import asyncio
import json
import math
import sys

import httpx

from .config import Settings


class EmbeddingError(Exception):
    """Falha explícita de infraestrutura ou de contrato dos vetores."""


def validate_vectors(vectors, count: int, dimensions: int) -> list[list[float]]:
    if not isinstance(vectors, list) or len(vectors) != count:
        raise EmbeddingError("O Ollama não retornou um vetor por texto enviado.")
    for vector in vectors:
        if not isinstance(vector, list) or len(vector) != dimensions:
            raise EmbeddingError(
                f"Dimensão de embeddings incompatível: esperados {dimensions} valores por vetor. "
                "Confira o modelo e OLLAMA_EMBEDDING_DIMENSIONS."
            )
        if any(type(value) not in {int, float} or not math.isfinite(value) for value in vector):
            raise EmbeddingError("O Ollama retornou um vetor com valores inválidos ou não finitos.")
        if not any(vector):
            raise EmbeddingError("O Ollama retornou um vetor nulo, incompatível com busca por cosseno.")
    return vectors


async def embed_texts(texts: list[str], settings: Settings, client: httpx.AsyncClient) -> list[list[float]]:
    """Gera um vetor por texto, preservando a ordem e recusando truncamento."""
    settings.validate()
    if not isinstance(texts, list) or not texts or any(
        not isinstance(text, str) or not text.strip() for text in texts
    ):
        raise ValueError("Informe uma lista não vazia de textos preenchidos para gerar embeddings.")

    try:
        response = await client.post(
            f"{settings.embeddings_base_url}/api/embed",
            json={"model": settings.ollama_embedding_model, "input": texts, "truncate": False},
            headers=settings.embeddings_headers,
            timeout=settings.ollama_embedding_timeout_seconds,
            follow_redirects=False,
        )
    except httpx.TimeoutException as exc:
        raise EmbeddingError("O Ollama excedeu o tempo de geração de embeddings. Confira o modelo e o timeout.") from exc
    except (httpx.RequestError, httpx.InvalidURL) as exc:
        if settings.embeddings_url:
            raise EmbeddingError(
                "Não consegui acessar o serviço de embeddings na VPS. Confira EMBEDDINGS_URL e a conexão HTTPS."
            ) from exc
        raise EmbeddingError("Não consegui acessar o Ollama local para gerar embeddings. Confira se está em execução.") from exc

    if response.status_code == 404:
        raise EmbeddingError(
            f"Modelo ou endpoint de embeddings não encontrado. Execute ollama pull {settings.ollama_embedding_model} "
            "e confira se a versão do Ollama suporta /api/embed."
        )
    if response.status_code == 400:
        raise EmbeddingError(
            "O Ollama recusou a entrada de embeddings. Confira o suporte do modelo e o limite de contexto; "
            "o truncamento automático está desativado."
        )
    if not response.is_success:
        raise EmbeddingError(f"O Ollama falhou ao gerar embeddings (HTTP {response.status_code}).")

    try:
        data = response.json()
    except ValueError as exc:
        raise EmbeddingError("O Ollama retornou JSON inválido ao gerar embeddings.") from exc

    vectors = data.get("embeddings") if isinstance(data, dict) else None
    return validate_vectors(vectors, len(texts), settings.ollama_embedding_dimensions)


async def check_embeddings():
    settings = Settings.from_env()
    # Textos sintéticos: verifica apenas a integração, sem acessar catálogo ou chat.
    texts = ["Um passeio ao ar livre em Brasília.", "Uma visita a um museu de arte."]
    async with httpx.AsyncClient(trust_env=False) as client:
        vectors = await embed_texts(texts, settings, client)
    return {
        "status": "ok",
        "model": settings.ollama_embedding_model,
        "dimensions": len(vectors[0]),
        "vectors": len(vectors),
        "norms": [round(math.hypot(*vector), 6) for vector in vectors],
    }


def main():
    try:
        result = asyncio.run(check_embeddings())
    except (EmbeddingError, ValueError) as exc:
        print(f"Falha na verificação de embeddings: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
