"""Cliente HTTP compartilhado para paginação determinística de tabelas no Supabase REST."""

from __future__ import annotations

from typing import Any
import httpx

from .errors import AssistantError


async def paginar_tabela_supabase(
    client: httpx.AsyncClient,
    *,
    supabase_url: str,
    supabase_key: str,
    tabela: str,
    params: dict[str, Any],
    page_size: int = 500,
    timeout: float = 12.0,
    max_registros: int = 20000,
) -> list[dict[str, Any]]:
    """Lê páginas sequenciais via PostgREST evitando truncamento silencioso em 1000 linhas."""
    base = f"{supabase_url.rstrip('/')}/rest/v1/{tabela}"
    headers = {"apikey": supabase_key, "Authorization": f"Bearer {supabase_key}"}
    resultados: list[dict[str, Any]] = []
    offset = 0

    while offset < max_registros:
        page_params = {**params, "limit": page_size, "offset": offset}
        resp = await client.get(base, params=page_params, headers=headers, timeout=timeout)
        if resp.status_code == 404:
            raise AssistantError(503, f"A tabela {tabela} não está disponível no Supabase.")
        resp.raise_for_status()
        page = resp.json()
        if not isinstance(page, list):
            raise ValueError(f"Resposta inválida da tabela {tabela}.")
        if not page:
            break
        resultados.extend(row for row in page if isinstance(row, dict))
        if len(page) < page_size:
            break
        offset += len(page)

    return resultados

