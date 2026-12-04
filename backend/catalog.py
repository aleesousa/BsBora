import json

import httpx
from pydantic import ValidationError

from .config import ROOT, Settings
from .contracts import Tour, validar_coordenadas_df
from .errors import AssistantError
from .cinema import load_cinema
from .events_adapter import load_events


def _carregar_passeio(row: object) -> Tour:
    if isinstance(row, dict):
        latitude, longitude = validar_coordenadas_df(row.get("latitude"), row.get("longitude"))
        # Usa a mesma caixa delimitadora do catálogo de locais fixos e da migração.
        if latitude is None or longitude is None or not (-16.1 < latitude < -15.45 and -48.3 < longitude < -47.3):
            latitude = longitude = None
        row = {**row, "latitude": latitude, "longitude": longitude}
    return Tour.model_validate(row)


async def load_catalog(settings: Settings, client: httpx.AsyncClient, *, all_records: bool = False) -> list[Tour]:
    if not settings.catalog_configured:
        raise AssistantError(503, "Configure a conexão pública do Supabase no backend/.env.")
    if settings.catalog_source == "supabase" and settings.catalog_table == "sessoes_cinema":
        return await load_cinema(settings, client)
    if settings.catalog_source == "supabase" and settings.catalog_table in ("eventos_sympla", "eventos_brasilia", "locais_osm"):
        return await load_events(settings, client)
    if settings.catalog_source == "demo":
        data = json.loads((ROOT / "web/dist/catalogo-demo.json").read_text(encoding="utf-8"))
    else:
        try:
            data = []
            seen_page_ends = set()
            while True:
                # As colunas geográficas podem faltar em versões anteriores da tabela.
                params = {"select": "*", "publicado": "eq.true",
                          "order": "codigo.asc" if all_records else "nome.asc", "limit": 201}
                if all_records:
                    # Avança pelo total recebido, inclusive se o servidor reduzir a página.
                    params["offset"] = len(data)
                response = await client.get(
                    f"{settings.supabase_url}/rest/v1/{settings.catalog_table}",
                    params=params, headers={"apikey": settings.supabase_publishable_key}, timeout=12,
                )
                if response.status_code == 404:
                    raise AssistantError(503, "A tabela do catálogo não está disponível. Confira as migrações e SUPABASE_CATALOG_TABLE.")
                response.raise_for_status()
                page = response.json()
                if not isinstance(page, list):
                    raise ValueError("Resposta de catálogo inválida.")
                data.extend(page)
                if not all_records or not page:
                    break
                page_end = page[-1].get("codigo") if isinstance(page[-1], dict) else None
                if not isinstance(page_end, str) or not page_end or page_end in seen_page_ends:
                    raise ValueError("Paginação do catálogo sem avanço.")
                seen_page_ends.add(page_end)
        except (httpx.HTTPError, ValueError) as exc:
            raise AssistantError(503, "Não foi possível consultar os passeios publicados no Supabase. Tente novamente.") from exc
    try:
        if not isinstance(data, list) or (not all_records and len(data) > 200):
            raise ValueError("Catálogo fora do limite desta versão.")
        tours = [_carregar_passeio(row) for row in data]
        if len({tour.codigo for tour in tours}) != len(tours):
            raise ValueError("Códigos duplicados.")
    except (ValidationError, ValueError) as exc:
        message = ("Catálogo inválido. Revise os dados antes de gerar documentos de busca." if all_records else
                   "Catálogo inválido ou acima de 200 registros. Revise os dados antes de usar o assistente.")
        raise AssistantError(503, message) from exc
    return [tour for tour in tours if settings.catalog_source == "demo" or tour.publicado]


