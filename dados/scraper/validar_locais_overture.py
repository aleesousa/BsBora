"""Validação e cobertura complementar de `locais_osm` via Overture Maps Places (DuckDB).

Cruza os locais existentes do OpenStreetMap com a base aberta Overture Maps Places
para classificar confiança (`confirmado`, `atencao`, `suspeito`) e preencher lacunas
de `comercio`, `cultura` e `lazer` no Distrito Federal sem depender da Overpass API.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
from difflib import SequenceMatcher
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import sys
import unicodedata
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dados.scraper._common import (
    DF_LAT_MAX,
    DF_LAT_MIN,
    DF_LON_MAX,
    DF_LON_MIN,
    TZ_BRASILIA,
    carregar_env,
    validar_lote_antes_upsert,
)
from dados.scraper.osm_overpass_locais import (
    COLUNAS_LOCAIS_OSM_SUPABASE,
    _IMAGEM_POR_CATEGORIA,
    _resolver_ra_por_coordenada,
)

logger = logging.getLogger("bsbora.scraper.overture")

DEFAULT_OVERTURE_RELEASE = "2026-11-18.0"

# Mapeamento explícito de `basic_category` (Overture) -> (categoria, categoria_grupo, subcategoria)
MAPA_CATEGORIA_OVERTURE: dict[str, tuple[str, str, str]] = {
    # Comércio / Lojas
    "fashion_and_apparel_store": ("Compras e Lojas", "comercio", "moda_vestuario"),
    "clothing_store": ("Compras e Lojas", "comercio", "moda_vestuario"),
    "shoe_store": ("Compras e Lojas", "comercio", "moda_vestuario"),
    "food_and_beverage_store": ("Compras e Lojas", "comercio", "mercado_alimentos"),
    "grocery_store": ("Compras e Lojas", "comercio", "mercado_alimentos"),
    "supermarket": ("Compras e Lojas", "comercio", "mercado_alimentos"),
    "hardware_home_and_garden_store": ("Compras e Lojas", "comercio", "casa_decoracao"),
    "furniture_store": ("Compras e Lojas", "comercio", "casa_decoracao"),
    "pharmacy_and_drug_store": ("Compras e Lojas", "comercio", "farmacia"),
    "animal_and_pet_store": ("Compras e Lojas", "comercio", "pet_shop"),
    "electronics_store": ("Compras e Lojas", "comercio", "eletronicos"),
    "book_store": ("Compras e Lojas", "comercio", "livraria"),
    "bookstore": ("Compras e Lojas", "comercio", "livraria"),
    "shopping_mall": ("Compras e Lojas", "comercio", "shopping"),
    "department_store": ("Compras e Lojas", "comercio", "shopping"),
    "gift_and_souvenir_store": ("Compras e Lojas", "comercio", "presentes_artesanato"),
    "sporting_goods_store": ("Compras e Lojas", "comercio", "esportes_loja"),
    "toy_and_game_store": ("Compras e Lojas", "comercio", "brinquedos_jogos"),
    # Cultura
    "historic_site": ("Cultura e Patrimônio", "cultura", "patrimonio_historico"),
    "museum": ("Museus e Galerias", "cultura", "museu"),
    "art_gallery": ("Museus e Galerias", "cultura", "galeria"),
    "movie_theater": ("Cinema e Teatro", "cultura", "cinema"),
    "cinema": ("Cinema e Teatro", "cultura", "cinema"),
    "performing_arts_theater": ("Cinema e Teatro", "cultura", "teatro"),
    "theater": ("Cinema e Teatro", "cultura", "teatro"),
    "library": ("Cultura e Patrimônio", "cultura", "biblioteca"),
    "cultural_center": ("Cultura e Patrimônio", "cultura", "centro_cultural"),
    # Lazer
    "park": ("Parques e Natureza", "lazer", "parque"),
    "botanical_garden": ("Parques e Natureza", "lazer", "parque"),
    "zoo": ("Parques e Natureza", "lazer", "zoologico"),
    "amusement_park": ("Esporte e Lazer", "lazer", "parque_diversoes"),
    "sports_and_recreation_venue": ("Esporte e Lazer", "lazer", "esporte_lazer"),
    "gym": ("Esporte e Lazer", "lazer", "academia_lazer"),
}


def normalizar_nome_busca(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode("ascii").lower()
    limpo = re.sub(r"[^a-z0-9\s]", " ", sem_acento)
    return " ".join(limpo.split())


def mapear_categoria_overture(basic_category: str | None) -> tuple[str, str, str] | None:
    if not basic_category:
        return None
    return MAPA_CATEGORIA_OVERTURE.get(str(basic_category).strip().lower())


def classificar_confianca_local(*, match_overture: bool, confianca_overture: float, ano_osm: int) -> str:
    if (match_overture and confianca_overture >= 0.7) or ano_osm >= 2024:
        return "confirmado"
    if ano_osm <= 2020 and not match_overture:
        return "suspeito"
    return "atencao"


def normalizar_registro_overture(
    row: dict[str, Any],
    *,
    coletado_em: str | None = None,
) -> dict[str, Any] | None:
    nome = str(row.get("nome") or "").strip()
    if not nome or len(nome) < 2:
        return None
    mapeado = mapear_categoria_overture(row.get("categoria"))
    if not mapeado:
        return None
    try:
        lat = float(row["lat"])
        lon = float(row["lon"])
    except (KeyError, TypeError, ValueError):
        return None
    if not (DF_LAT_MIN <= lat <= DF_LAT_MAX and DF_LON_MIN <= lon <= DF_LON_MAX):
        return None

    cat_label, grupo, sub = mapeado
    oid = str(row.get("id") or "").strip()
    if not oid:
        return None
    short_id = hashlib.sha256(oid.encode("utf-8")).hexdigest()[:16]
    id_evento = f"OVR-{short_id}"
    ra = _resolver_ra_por_coordenada(lat, lon)
    ts = coletado_em or datetime.now(TZ_BRASILIA).isoformat(timespec="seconds")
    hash_conteudo = hashlib.sha256(f"{id_evento}|{nome}|{grupo}|{sub}|{round(lat, 5)}|{round(lon, 5)}".encode("utf-8")).hexdigest()[:16]

    return {
        "id_evento": id_evento,
        "fonte": "overture_places",
        "nome_evento": nome,
        "categoria": cat_label,
        "categoria_grupo": grupo,
        "subcategoria": sub,
        "cuisine": None,
        "horario_funcionamento": None,
        "osm_tag": f"overture:{row.get('categoria')}",
        "telefone": None,
        "regiao_administrativa": ra,
        "endereco": f"{ra}, Brasília - DF",
        "bairro": ra,
        "latitude": round(lat, 6),
        "longitude": round(lon, 6),
        "gratuito": grupo in ("cultura", "lazer") and sub in ("parque", "biblioteca", "patrimonio_historico"),
        "preco_minimo": 0.0 if (grupo in ("cultura", "lazer") and sub in ("parque", "biblioteca", "patrimonio_historico")) else None,
        "imagem_url": _IMAGEM_POR_CATEGORIA.get(cat_label, _IMAGEM_POR_CATEGORIA.get("Compras e Lojas", "https://upload.wikimedia.org/wikipedia/commons/thumb/3/3e/Brasilia_DF_Montagem.jpg/800px-Brasilia_DF_Montagem.jpg")),
        "url_evento": "https://overturemaps.org",
        "publicado": True,
        "hash_conteudo": hash_conteudo,
        "coletado_em": ts,
        "falhas_ausencia_consecutivas": 0,
    }


def deduplicar_contra_existentes(
    candidatos: list[dict[str, Any]],
    existentes: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Remove candidatos Overture que já possuem correspondente próximo e de nome similar."""
    grade: dict[tuple[int, int], list[tuple[str, float, float]]] = {}
    for ex in existentes:
        lat, lon = ex.get("latitude"), ex.get("longitude")
        if lat is None or lon is None:
            continue
        nome_ex = normalizar_nome_busca(str(ex.get("nome_evento") or ""))
        if not nome_ex:
            continue
        key = (int(round(float(lat) * 500)), int(round(float(lon) * 500)))
        grade.setdefault(key, []).append((nome_ex, float(lat), float(lon)))

    novos: list[dict[str, Any]] = []
    vistos: set[str] = set()
    for cand in candidatos:
        eid = str(cand.get("id_evento") or "")
        if eid in vistos:
            continue
        lat, lon = float(cand["latitude"]), float(cand["longitude"])
        nome_c = normalizar_nome_busca(str(cand.get("nome_evento") or ""))
        cy, cx = int(round(lat * 500)), int(round(lon * 500))
        duplicado = False
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                for nome_ex, lat_ex, lon_ex in grade.get((cy + dy, cx + dx), ()):
                    if abs(lat - lat_ex) <= 0.0012 and abs(lon - lon_ex) <= 0.0012:
                        if SequenceMatcher(None, nome_c, nome_ex).ratio() >= 0.72 or (
                            nome_c and (nome_c in nome_ex or nome_ex in nome_c)
                        ):
                            duplicado = True
                            break
                if duplicado:
                    break
            if duplicado:
                break
        if not duplicado:
            vistos.add(eid)
            novos.append(cand)
    return novos


def consultar_overture_df_duckdb(
    parquet_cache: Path | None = None,
    *,
    release: str = DEFAULT_OVERTURE_RELEASE,
    min_confianca: float = 0.8,
) -> list[dict[str, Any]]:
    """Consulta Overture Maps Places para a caixa estrita do DF via DuckDB."""
    import duckdb

    con = duckdb.connect()
    if parquet_cache is not None and parquet_cache.is_file():
        fonte_sql = f"read_parquet('{parquet_cache}')"
        query = f"""
            SELECT id, nome, confidence, categoria, lat, lon
            FROM {fonte_sql}
            WHERE confidence >= {float(min_confianca)}
              AND lat BETWEEN {DF_LAT_MIN} AND {DF_LAT_MAX}
              AND lon BETWEEN {DF_LON_MIN} AND {DF_LON_MAX}
        """
    else:
        con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';")
        s3_glob = f"s3://overturemaps-us-west-2/release/{release}/theme=places/type=place/*.parquet"
        query = f"""
            SELECT
                p.id,
                p.names.primary AS nome,
                p.confidence,
                p.basic_category AS categoria,
                p.bbox.ymin AS lat,
                p.bbox.xmin AS lon
            FROM read_parquet('{s3_glob}', hive_partitioning=true) AS p
            WHERE p.confidence >= {float(min_confianca)}
              AND p.bbox.ymin BETWEEN {DF_LAT_MIN} AND {DF_LAT_MAX}
              AND p.bbox.xmin BETWEEN {DF_LON_MIN} AND {DF_LON_MAX}
              AND p.names.primary IS NOT NULL
        """
    rows = con.execute(query).fetchall()
    return [
        {"id": r[0], "nome": r[1], "confidence": float(r[2] or 0.0), "categoria": r[3], "lat": r[4], "lon": r[5]}
        for r in rows
    ]


def sincronizar_overture_supabase(
    registros: list[dict[str, Any]],
    *,
    lote_tamanho: int = 100,
) -> int:
    """Valida e envia registros complementares do Overture para `locais_osm` no Supabase."""
    if not registros:
        return 0
    carregar_env(ROOT / "backend" / ".env")
    supabase_url = (os.environ.get("SUPABASE_URL") or os.environ.get("VITE_SUPABASE_URL") or "").rstrip("/")
    supabase_key = (
        os.environ.get("SUPABASE_SECRET_KEY")
        or os.environ.get("SUPABASE_SERVICE_KEY")
        or os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
        or ""
    )
    if not supabase_url or not supabase_key:
        raise RuntimeError("Credenciais do Supabase (SUPABASE_URL / SUPABASE_SERVICE_KEY) não configuradas.")

    validos, descartados = validar_lote_antes_upsert(registros, modo="osm")
    if descartados:
        logger.info("validar_lote_antes_upsert descartou %d registros Overture.", descartados)
    if not validos:
        return 0

    endpoint = f"{supabase_url}/rest/v1/locais_osm?on_conflict=id_evento"
    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates",
    }
    preparados = [{k: v for k, v in ev.items() if k in COLUNAS_LOCAIS_OSM_SUPABASE} for ev in validos]
    total = 0
    with httpx.Client(timeout=20.0) as client:
        for i in range(0, len(preparados), lote_tamanho):
            lote = preparados[i : i + lote_tamanho]
            resp = client.post(endpoint, json=lote, headers=headers)
            if resp.status_code in (200, 201):
                total += len(lote)
            else:
                raise RuntimeError(f"Erro Supabase locais_osm ({resp.status_code}): {resp.text[:200]}")
    return total


def main() -> int:
    parser = argparse.ArgumentParser(description="Coleta complementar Overture Maps para locais_osm (DF).")
    parser.add_argument("--parquet-cache", type=Path, default=None, help="Parquet local opcional para evitar leitura S3.")
    parser.add_argument("--min-confianca", type=float, default=0.8, help="Confiança mínima Overture (padrão: 0.8).")
    parser.add_argument("--limite", type=int, default=0, help="Limite opcional de registros novos.")
    parser.add_argument("--sem-supabase", action="store_true", help="Não grava no Supabase (apenas resumo).")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    brutos = consultar_overture_df_duckdb(args.parquet_cache, min_confianca=args.min_confianca)
    agora_iso = datetime.now(TZ_BRASILIA).isoformat(timespec="seconds")
    normalizados = [
        rec for r in brutos if (rec := normalizar_registro_overture(r, coletado_em=agora_iso)) is not None
    ]
    if args.limite and args.limite > 0:
        normalizados = normalizados[: args.limite]

    contagem = Counter(r["categoria_grupo"] for r in normalizados)
    logger.info("Overture DF filtrados: %d registros (%s)", len(normalizados), dict(contagem))

    if not args.sem_supabase:
        qtd = sincronizar_overture_supabase(normalizados)
        logger.info("Sincronizados %d registros Overture em locais_osm.", qtd)
    return 0


if __name__ == "__main__":
    sys.exit(main())
