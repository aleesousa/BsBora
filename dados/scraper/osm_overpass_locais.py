"""Coletor via API Overpass (OpenStreetMap) de Bares, Cafés, Parques, Teatros e Cinemas do DF.

Consulta a API pública e gratuita Overpass (`https://overpass-api.de/api/interpreter`,
sem necessidade de API key) dentro do bounding box do Distrito Federal para descobrir
automaticamente estabelecimentos e espaços reais com coordenadas geográficas, endereço
e horário de funcionamento.

Em ambientes offline ou em caso de indisponibilidade da API (RNF05), utiliza
snapshot local em disco (`eventos_osm_brasilia.json`) ou base mínima curada.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import logging
import math
import os
import re
import sys
import time
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dados.scraper._common import (  # noqa: E402
    COLUNAS_EVENTOS,
    DF_LAT_MAX,
    DF_LAT_MIN,
    DF_LON_MAX,
    DF_LON_MIN,
    DIAS_SEMANA_PT,
    TZ_BRASILIA,
    calcular_proximo_dia_semana as _calcular_proximo_dia_semana,
    carregar_env,
    configurar_stdio_utf8,
    despublicar_eventos_vencidos_supabase,
    gerar_hash_conteudo as _gerar_hash_conteudo,
    httpx,
    salvar_csv_eventos,
    salvar_json_eventos,
    salvar_metricas_json,
    sincronizar_supabase_eventos,
    validar_lote_antes_upsert,
)

try:
    from dados.scraper.sympla_eventos import RA_COORDINATES  # noqa: E402
except Exception:
    RA_COORDINATES = {
        "plano piloto": (-15.7975, -47.8919),
        "aguas claras": (-15.8398, -48.0267),
        "taguatinga": (-15.8333, -48.0567),
        "guara": (-15.8236, -47.9806),
        "ceilandia": (-15.8178, -48.1097),
        "samambaia": (-15.8744, -48.0872),
        "gama": (-16.0178, -48.0647),
        "sobradinho": (-15.6547, -47.7942),
        "planaltina": (-15.6200, -47.6500),
        "lago sul": (-15.8450, -47.8719),
        "lago norte": (-15.7333, -47.8500),
        "sudoeste/octogonal": (-15.7981, -47.9250),
        "nucleo bandeirante": (-15.8708, -47.9678),
        "vicente pires": (-15.8056, -48.0333),
        "brazlandia": (-15.6694, -48.2003),
    }

carregar_env()
configurar_stdio_utf8()

logger = logging.getLogger("bsbora.scraper.osm_overpass")

OVERPASS_ENDPOINTS = (
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
)
DF_BBOX = (-16.08, -48.29, -15.50, -47.30)  # (south, west, north, east)

_IMAGEM_POR_CATEGORIA: dict[str, str] = {
    "Bares, Pubs e Vida Noturna": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
    "Gastronomia, Lazer e Feiras": "https://images.unsplash.com/photo-1495474472287-4d71bcdd2085?w=800&q=80",
    "Lojas e Comércio": "https://images.unsplash.com/photo-1441986300917-64674bd600d8?w=800&q=80",
    "Teatro e Artes Cênicas": "https://images.unsplash.com/photo-1503095396549-807759245b35?w=800&q=80",
    "Cultura, Museus e Teatros": "https://images.unsplash.com/photo-1518998053901-5348d3961a04?w=800&q=80",
    "Cinema e Audiovisual": "https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=800&q=80",
    "Ecoturismo & Natureza Ativa": "https://images.unsplash.com/photo-1441974231531-c6227db76b6e?w=800&q=80",
    "Lazer, Esporte e Turismo": "https://images.unsplash.com/photo-1517649763962-0c623066013b?w=800&q=80",
}

COLUNAS_OSM_DETALHADAS: list[str] = COLUNAS_EVENTOS + [
    "categoria_grupo",
    "subcategoria",
    "cuisine",
    "horario_funcionamento",
    "osm_tag",
    "telefone",
]

_RA_DISPLAY_MAP: dict[str, str] = {
    "plano piloto": "Plano Piloto",
    "aguas claras": "Águas Claras",
    "arniqueira": "Arniqueira",
    "brazlandia": "Brazlândia",
    "candangolandia": "Candangolândia",
    "ceilandia": "Ceilândia",
    "cruzeiro": "Cruzeiro",
    "fercal": "Fercal",
    "gama": "Gama",
    "guara": "Guará",
    "itapoa": "Itapoã",
    "jardim botanico": "Jardim Botânico",
    "lago norte": "Lago Norte",
    "lago sul": "Lago Sul",
    "nucleo bandeirante": "Núcleo Bandeirante",
    "paranoa": "Paranoá",
    "park way": "Park Way",
    "planaltina": "Planaltina",
    "recanto das emas": "Recanto das Emas",
    "riacho fundo": "Riacho Fundo",
    "riacho fundo ii": "Riacho Fundo II",
    "samambaia": "Samambaia",
    "santa maria": "Santa Maria",
    "sao sebastiao": "São Sebastião",
    "scia/estrutural": "SCIA/Estrutural",
    "sia": "SIA",
    "sobradinho": "Sobradinho",
    "sobradinho ii": "Sobradinho II",
    "sol nascente/por do sol": "Sol Nascente/Pôr do Sol",
    "sudoeste/octogonal": "Sudoeste/Octogonal",
    "taguatinga": "Taguatinga",
    "varjao": "Varjão",
    "vicente pires": "Vicente Pires",
}

_FALLBACK_OSM_ELEMENTOS: list[dict[str, Any]] = [
    {
        "type": "node",
        "id": 990001001,
        "lat": -15.7929,
        "lon": -47.8825,
        "tags": {
            "name": "Conic — Espaço Cultural e Bares (OSM)",
            "amenity": "bar",
            "addr:street": "Setor de Diversões Sul",
            "addr:suburb": "Asa Sul",
        },
    },
    {
        "type": "node",
        "id": 990001002,
        "lat": -15.7642,
        "lon": -47.8821,
        "tags": {
            "name": "Ernesto Cafés Especiais — 115 Sul / Asa Norte (OSM)",
            "amenity": "cafe",
            "addr:street": "CLS 115 Bloco C",
            "addr:suburb": "Asa Sul",
        },
    },
    {
        "type": "way",
        "id": 990001003,
        "center": {"lat": -15.7995, "lon": -47.9042},
        "tags": {
            "name": "Parque da Cidade Dona Sarah Kubitschek (OSM)",
            "leisure": "park",
            "addr:suburb": "Asa Sul",
        },
    },
]


@dataclass
class MetricasOSM:
    """Métricas de observabilidade da coleta via API Overpass (OpenStreetMap)."""

    executado_em: str = ""
    eventos_validos: int = 0
    total_coletados: int = 0
    total_duplicatas: int = 0
    tentativa_rede: bool = False
    sucesso_rede: bool = False
    usou_fallback: bool = False
    origem_tipo: str = "live"
    idade_snapshot_dias: int = 0
    quantidade_descartados: int = 0
    quantidade_descartados_vencidos: int = 0
    duracao_segundos: float = 0.0
    distribuicao_ra: dict[str, int] = field(default_factory=dict)
    distribuicao_categoria: dict[str, int] = field(default_factory=dict)
    distribuicao_grupo: dict[str, int] = field(default_factory=dict)
    distribuicao_subcategoria: dict[str, int] = field(default_factory=dict)
    subconsultas_falhas: list[str] = field(default_factory=list)
    ausencias_incrementadas: int = 0
    despublicados_ausencia: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _resolver_ra_por_coordenada(lat: float, lon: float) -> str:
    melhor_chave = "plano piloto"
    menor_dist = float("inf")
    for chave, (clat, clon) in RA_COORDINATES.items():
        dist = math.hypot(lat - clat, lon - clon)
        if dist < menor_dist:
            menor_dist = dist
            melhor_chave = chave
    return _RA_DISPLAY_MAP.get(melhor_chave, melhor_chave.title())


def _classificar_local_osm(tags: dict[str, Any], nome: str = "") -> tuple[str, str, str, str, str]:
    """Retorna `(categoria_canonica, categoria_grupo, subcategoria, hora_inicio, hora_fim)`."""
    amenity = str(tags.get("amenity", "")).lower().strip()
    shop = str(tags.get("shop", "")).lower().strip()
    leisure = str(tags.get("leisure", "")).lower().strip()
    tourism = str(tags.get("tourism", "")).lower().strip()
    cuisine = str(tags.get("cuisine", "")).lower().strip()
    nome_l = nome.lower().strip()

    # 1. Cultura e Audiovisual
    if amenity == "cinema":
        return "Cinema e Audiovisual", "cultura", "cinema", "14:00", "22:30"
    if amenity in ("theatre", "arts_centre"):
        return "Teatro e Artes Cênicas", "cultura", "teatro", "19:00", "22:00"
    if tourism in ("museum", "gallery") or amenity == "library":
        return "Cultura, Museus e Teatros", "cultura", "museu_galeria", "09:00", "18:00"

    # 2. Lazer, Parques, Turismo e Esportes
    if leisure in ("park", "garden", "nature_reserve"):
        return "Ecoturismo & Natureza Ativa", "lazer", "parque_natureza", "07:00", "18:00"
    if tourism in ("attraction", "viewpoint", "zoo", "theme_park"):
        return "Lazer, Esporte e Turismo", "lazer", "turismo_atracoes", "09:00", "18:00"
    if leisure in ("sports_centre", "bowling_alley", "escape_game", "amusement_arcade"):
        return "Lazer, Esporte e Turismo", "lazer", "esporte_lazer", "08:00", "22:00"

    # 3. Gastronomia (Bares, Cafeterias, Pizzarias, Fast Food, Sorveterias, Padarias, Restaurantes)
    if amenity in ("bar", "pub", "nightclub", "biergarten"):
        sub = "vida_noturna" if amenity == "nightclub" else "bar"
        return "Bares, Pubs e Vida Noturna", "gastronomia", sub, "18:00", "01:00"
    if ("pizza" in cuisine or "pizzaria" in nome_l) and (amenity in ("restaurant", "fast_food", "") or shop == "pastry"):
        return "Gastronomia, Lazer e Feiras", "gastronomia", "pizzaria", "18:00", "23:30"
    if amenity == "cafe" or shop == "coffee" or "coffee" in cuisine or "cafeteria" in nome_l:
        return "Gastronomia, Lazer e Feiras", "gastronomia", "cafeteria", "08:00", "20:00"
    if (
        amenity == "ice_cream"
        or any(k in cuisine for k in ("ice_cream", "açaí", "acai"))
        or any(k in nome_l for k in ("sorveteria", "gelato", "açaí", "acai"))
    ):
        return "Gastronomia, Lazer e Feiras", "gastronomia", "sorveteria", "11:00", "22:00"
    if amenity in ("fast_food", "food_court") or any(
        k in cuisine for k in ("burger", "sandwich", "hot_dog", "kebab", "tacos", "pastel", "snack")
    ):
        return "Gastronomia, Lazer e Feiras", "gastronomia", "fast_food", "11:00", "23:00"
    if shop in ("bakery", "pastry", "confectionery", "chocolate", "deli"):
        return "Gastronomia, Lazer e Feiras", "gastronomia", "padaria", "07:00", "20:00"
    if amenity == "restaurant":
        return "Gastronomia, Lazer e Feiras", "gastronomia", "restaurante", "11:30", "23:00"

    # 4. Lojas e Comércios
    if shop:
        if shop in ("mall", "department_store"):
            return "Lojas e Comércio", "lojas", "shopping", "10:00", "22:00"
        if shop in ("books", "stationery", "music"):
            return "Lojas e Comércio", "lojas", "livraria_papelaria", "09:00", "20:00"
        if shop in ("clothes", "shoes", "boutique", "jewelry", "watches", "bag", "optician", "cosmetics", "perfumery"):
            return "Lojas e Comércio", "lojas", "moda_beleza", "09:00", "21:00"
        if shop in ("gift", "art", "craft", "florist", "toys", "games"):
            return "Lojas e Comércio", "lojas", "arte_presentes", "09:00", "20:00"
        if shop in ("electronics", "computer", "mobile_phone", "sports", "bicycle"):
            return "Lojas e Comércio", "lojas", "tecnologia_esporte", "09:00", "20:00"
        if shop in ("supermarket", "convenience", "beverages", "wine", "pet", "butcher", "greengrocer"):
            return "Lojas e Comércio", "lojas", "mercado_conveniencia", "08:00", "22:00"
        return "Lojas e Comércio", "lojas", "outras_lojas", "09:00", "19:00"

    return "Eventos Culturais", "cultura", "outros_culturais", "10:00", "20:00"


def _classificar_snapshot_legado(ev: dict[str, Any]) -> tuple[str, str]:
    """Infere `(categoria_grupo, subcategoria)` para snapshots antigos usando tags, categoria original e nome."""
    tags_snap: dict[str, Any] = {}
    osm_tag = str(ev.get("osm_tag") or "").strip()
    if "=" in osm_tag:
        k_tag, v_tag = osm_tag.split("=", 1)
        tags_snap[k_tag.strip()] = v_tag.strip()
    if ev.get("cuisine"):
        tags_snap["cuisine"] = ev["cuisine"]

    nome = str(ev.get("nome_evento") or "")
    if tags_snap:
        _, grp, sub, _, _ = _classificar_local_osm(tags_snap, nome)
        return grp, sub

    cat_orig = str(ev.get("categoria") or "").strip()
    nome_l = nome.lower()
    if cat_orig == "Bares, Pubs e Vida Noturna":
        return "gastronomia", ("vida_noturna" if any(k in nome_l for k in ("boate", "nightclub", "club")) else "bar")
    if cat_orig == "Cinema e Audiovisual":
        return "cultura", "cinema"
    if cat_orig == "Teatro e Artes Cênicas":
        return "cultura", "teatro"
    if cat_orig == "Cultura, Museus e Teatros":
        return "cultura", "museu_galeria"
    if cat_orig == "Ecoturismo & Natureza Ativa":
        return "lazer", "parque_natureza"
    if cat_orig == "Lazer, Esporte e Turismo":
        return "lazer", "turismo_atracoes"
    if cat_orig == "Lojas e Comércio":
        return "lojas", "outras_lojas"
    if cat_orig in ("Gastronomia, Lazer e Feiras", "Gastronomia"):
        if "pizza" in nome_l:
            return "gastronomia", "pizzaria"
        if any(k in nome_l for k in ("café", "cafe", "coffee", "cafeteria")):
            return "gastronomia", "cafeteria"
        if any(k in nome_l for k in ("sorvet", "gelato", "açaí", "acai")):
            return "gastronomia", "sorveteria"
        if any(k in nome_l for k in ("padaria", "panificadora", "confeitaria")):
            return "gastronomia", "padaria"
        if any(k in nome_l for k in ("burger", "hamburgu", "lanch")):
            return "gastronomia", "fast_food"
        return "gastronomia", "restaurante"

    _, grp, sub, _, _ = _classificar_local_osm({}, nome)
    return grp, sub


def _mapear_categoria_osm(tags: dict[str, Any]) -> tuple[str, str, str]:
    """Retorna (categoria, hora_inicio_padrao, hora_fim_padrao) mantendo compatibilidade."""
    categoria, _, _, h_ini, h_fim = _classificar_local_osm(tags)
    return categoria, h_ini, h_fim


def _normalizar_hora_osm(hora: str, fallback: str) -> str:
    if hora == "24:00":
        return "23:59"
    try:
        hh, mm = map(int, hora.split(":"))
    except ValueError:
        return fallback
    if 0 <= hh <= 23 and 0 <= mm <= 59:
        return f"{hh:02d}:{mm:02d}"
    return fallback


def _extrair_horario_abertura(opening_hours: str, padrao_ini: str, padrao_fim: str) -> tuple[str, str]:
    """Extrai o primeiro par HH:MM-HH:MM de `opening_hours` do OSM normalizando `24:00` para `23:59`."""
    m = re.search(r"(\d{2}:\d{2})\s*-\s*(\d{2}:\d{2})", opening_hours or "")
    if m:
        return (
            _normalizar_hora_osm(m.group(1), padrao_ini),
            _normalizar_hora_osm(m.group(2), padrao_fim),
        )
    return padrao_ini, padrao_fim


def _identificar_tag_osm(tags: dict[str, Any]) -> str:
    for chave in ("amenity", "shop", "tourism", "leisure"):
        val = str(tags.get(chave) or "").strip()
        if val:
            return f"{chave}={val}"
    return ""


def normalizar_elemento_osm(
    el: dict[str, Any],
    *,
    data_iso: str,
    dia_semana: str,
    coletado_em: str,
    origem_tipo: str = "live",
) -> dict[str, Any] | None:
    """Converte um elemento bruto do Overpass JSON para o contrato `COLUNAS_EVENTOS` + subcategorias."""
    tags = el.get("tags") or {}
    nome = str(tags.get("name") or "").strip()
    if len(nome) < 3:
        return None

    el_type = str(el.get("type") or "node").strip()
    el_id = el.get("id")
    if el_id is None:
        return None

    lat = el.get("lat") if el.get("lat") is not None else (el.get("center") or {}).get("lat")
    lon = el.get("lon") if el.get("lon") is not None else (el.get("center") or {}).get("lon")
    if lat is None or lon is None:
        return None

    lat_f, lon_f = float(lat), float(lon)
    if not (DF_LAT_MIN <= lat_f <= DF_LAT_MAX and DF_LON_MIN <= lon_f <= DF_LON_MAX):
        return None

    categoria, categoria_grupo, subcategoria, padrao_ini, padrao_fim = _classificar_local_osm(tags, nome)
    horario_funcionamento = str(tags.get("opening_hours") or "").strip()
    h_ini, h_fim = _extrair_horario_abertura(horario_funcionamento, padrao_ini, padrao_fim)

    rua = str(tags.get("addr:street") or "").strip()
    num = str(tags.get("addr:housenumber") or "").strip()
    bairro = str(tags.get("addr:suburb") or "").strip()
    endereco = ", ".join(p for p in [f"{rua} {num}".strip(), bairro, "Brasília - DF"] if p)

    website = str(tags.get("website") or tags.get("contact:website") or "").strip()
    if website and not website.startswith(("http://", "https://")):
        website = f"https://{website}"
    url_evento = website or f"https://www.openstreetmap.org/{el_type}/{el_id}"

    ra = _resolver_ra_por_coordenada(lat_f, lon_f)
    gratuito = categoria in ("Ecoturismo & Natureza Ativa",)

    registro: dict[str, Any] = {
        "id_evento": f"OSM-{el_type}-{el_id}",
        "fonte": "osm_overpass",
        "nome_evento": nome,
        "categoria": categoria,
        "categoria_grupo": categoria_grupo,
        "subcategoria": subcategoria,
        "cuisine": str(tags.get("cuisine") or "").strip(),
        "horario_funcionamento": horario_funcionamento,
        "osm_tag": _identificar_tag_osm(tags),
        "telefone": str(tags.get("phone") or tags.get("contact:phone") or "").strip(),
        "data_inicio": data_iso,
        "hora_inicio": h_ini,
        "data_fim": data_iso,
        "hora_fim": h_fim,
        "dia_semana": dia_semana,
        "local_nome": nome,
        "endereco": endereco,
        "bairro": bairro,
        "regiao_administrativa": ra,
        "latitude": round(lat_f, 6),
        "longitude": round(lon_f, 6),
        "organizador": "OpenStreetMap / Comunidade DF",
        "gratuito": gratuito,
        "preco_minimo": 0.0 if gratuito else None,
        "imagem_url": _IMAGEM_POR_CATEGORIA.get(categoria, _IMAGEM_POR_CATEGORIA["Bares, Pubs e Vida Noturna"]),
        "url_evento": url_evento,
        "publicado": True,
        "hash_conteudo": "",
        "coletado_em": coletado_em,
        "origem_tipo": origem_tipo,
        "verificado_em": coletado_em,
    }
    registro["hash_conteudo"] = _gerar_hash_conteudo(registro)
    return registro


OVERPASS_SUBQUERIES: tuple[tuple[str, str], ...] = (
    (
        "gastronomia",
        f"""
[out:json][timeout:30];
(
  nwr["amenity"~"^(bar|pub|nightclub|biergarten|cafe|fast_food|food_court|restaurant|ice_cream)$"]["name"]{DF_BBOX};
  nwr["shop"~"^(bakery|pastry|confectionery|chocolate|coffee|deli)$"]["name"]{DF_BBOX};
);
out center tags;
""".strip(),
    ),
    (
        "lojas_nodes",
        f"""
[out:json][timeout:30];
(
  node["shop"]["shop"!~"^(car_repair|car_parts|tyres|car_wash|funeral_directors|bakery|pastry|confectionery|chocolate|coffee|deli)$"]["name"]{DF_BBOX};
);
out tags;
""".strip(),
    ),
    (
        "lojas_ways",
        f"""
[out:json][timeout:30];
(
  way["shop"]["shop"!~"^(car_repair|car_parts|tyres|car_wash|funeral_directors|bakery|pastry|confectionery|chocolate|coffee|deli)$"]["name"]{DF_BBOX};
  relation["shop"]["shop"!~"^(car_repair|car_parts|tyres|car_wash|funeral_directors|bakery|pastry|confectionery|chocolate|coffee|deli)$"]["name"]{DF_BBOX};
);
out center tags;
""".strip(),
    ),
    (
        "cultura_lazer",
        f"""
[out:json][timeout:30];
(
  nwr["amenity"~"^(cinema|theatre|arts_centre|library)$"]["name"]{DF_BBOX};
  nwr["tourism"~"^(museum|gallery|attraction|viewpoint|zoo|theme_park)$"]["name"]{DF_BBOX};
  nwr["leisure"~"^(park|garden|nature_reserve|sports_centre|bowling_alley|escape_game|amusement_arcade)$"]["name"]{DF_BBOX};
);
out center tags;
""".strip(),
    ),
)


CACHE_GRUPO_OSM_TTL_HORAS = 72.0


def _caminho_cache_grupo_osm(grupo: str) -> Path:
    return ROOT / "dados" / "scraper" / f"osm_cache_{grupo}.json"


def _carregar_cache_grupo_osm(
    grupo: str,
    *,
    max_idade_horas: float = CACHE_GRUPO_OSM_TTL_HORAS,
    agora: datetime | None = None,
) -> list[dict[str, Any]]:
    cache_path = _caminho_cache_grupo_osm(grupo)
    if not cache_path.is_file():
        return []
    try:
        dados = json.loads(cache_path.read_text(encoding="utf-8"))
        ref = agora or datetime.now(TZ_BRASILIA)
        if isinstance(dados, dict) and isinstance(dados.get("elementos"), list):
            salvo_em_raw = dados.get("salvo_em")
            if isinstance(salvo_em_raw, str) and salvo_em_raw.strip():
                salvo_em = datetime.fromisoformat(salvo_em_raw)
                if salvo_em.tzinfo is None:
                    salvo_em = salvo_em.replace(tzinfo=TZ_BRASILIA)
                if (ref - salvo_em).total_seconds() > max_idade_horas * 3600:
                    logger.warning("Cache OSM do grupo '%s' expirado (> %.0fh); ignorando.", grupo, max_idade_horas)
                    return []
            return [el for el in dados["elementos"] if isinstance(el, dict)]
        if isinstance(dados, list):
            idade_seg = ref.timestamp() - cache_path.stat().st_mtime
            if idade_seg > max_idade_horas * 3600:
                logger.warning("Cache legado OSM do grupo '%s' expirado (> %.0fh); ignorando.", grupo, max_idade_horas)
                return []
            return [el for el in dados if isinstance(el, dict)]
    except Exception:
        return []
    return []


def consultar_overpass_df(
    timeout: float = 45.0,
    *,
    falhas_out: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Executa subconsultas Overpass QL por grupo na API pública do OpenStreetMap com mirrors e cache por grupo."""
    if httpx is None:
        raise RuntimeError("httpx não instalado para consultar Overpass API.")
    headers = {"User-Agent": "BSBora-DataPipeline/1.0 (https://github.com/aleesousa/BsBora)"}
    elementos_por_chave: dict[tuple[str, Any], dict[str, Any]] = {}
    subconsultas_ok = 0
    ultimo_erro: Exception | None = None

    with httpx.Client(timeout=timeout) as client:
        for idx, (grupo, query) in enumerate(OVERPASS_SUBQUERIES):
            if idx > 0:
                time.sleep(1.2)
            sucesso_grupo = False
            for endpoint in OVERPASS_ENDPOINTS:
                try:
                    resp = client.post(endpoint, data={"data": query}, headers=headers)
                    resp.raise_for_status()
                    payload = resp.json()
                    elementos = payload.get("elements", [])
                    if isinstance(elementos, list):
                        validos_grupo = [el for el in elementos if isinstance(el, dict)]
                        for el in validos_grupo:
                            elementos_por_chave[(str(el.get("type") or "node"), el.get("id"))] = el
                        try:
                            payload_cache = {
                                "salvo_em": datetime.now(TZ_BRASILIA).isoformat(timespec="seconds"),
                                "elementos": validos_grupo,
                            }
                            _escrever_arquivo_atomico(
                                _caminho_cache_grupo_osm(grupo),
                                json.dumps(payload_cache, ensure_ascii=False),
                            )
                        except Exception:
                            pass
                    sucesso_grupo = True
                    subconsultas_ok += 1
                    break
                except Exception as exc:
                    ultimo_erro = exc
                    logger.debug("Mirror Overpass falhou (%s, grupo=%s): %s", endpoint, grupo, exc)
                    continue
            if not sucesso_grupo:
                logger.warning("Subconsulta Overpass '%s' falhou em todos os mirrors.", grupo)
                if falhas_out is not None:
                    falhas_out.append(grupo)
                for el in _carregar_cache_grupo_osm(grupo):
                    elementos_por_chave[(str(el.get("type") or "node"), el.get("id"))] = {**el, "_origem_cache": True}

    if subconsultas_ok == 0:
        raise RuntimeError(f"Todos os endpoints Overpass falharam: {ultimo_erro}")
    return list(elementos_por_chave.values())


def _selecionar_balanceado(registros: list[dict[str, Any]], limite: int) -> list[dict[str, Any]]:
    """Quando `limite > 0`, seleciona em rodízio entre subcategorias para manter diversidade."""
    if not limite or len(registros) <= limite:
        return registros
    filas: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in registros:
        filas[r.get("subcategoria") or r.get("categoria") or "outros"].append(r)

    selecionados: list[dict[str, Any]] = []
    chaves = list(filas.keys())
    idx = 0
    while len(selecionados) < limite and chaves:
        chave = chaves[idx % len(chaves)]
        fila = filas[chave]
        if fila:
            selecionados.append(fila.pop(0))
            idx += 1
        else:
            chaves.remove(chave)
    return selecionados


def coletar_eventos_osm_com_metricas(
    *,
    permitir_fallback: bool = True,
    limite: int = 0,
    ref_date: datetime | None = None,
) -> tuple[list[dict[str, Any]], MetricasOSM]:
    """Coleta locais reais do DF via Overpass API com fallback RNF05."""
    inicio_perf = time.perf_counter()
    agora = ref_date or datetime.now(TZ_BRASILIA)
    agora_iso = agora.isoformat(timespec="seconds")
    dt_alvo = _calcular_proximo_dia_semana(5, 0, ref_date=agora)  # próximo sábado
    data_iso = dt_alvo.strftime("%Y-%m-%d")
    dia_semana = DIAS_SEMANA_PT[dt_alvo.weekday()]

    metricas = MetricasOSM(executado_em=agora_iso, tentativa_rede=True)
    elementos: list[dict[str, Any]] = []
    origem_tipo = "live"

    falhas_subconsultas: list[str] = []
    try:
        import inspect

        if "falhas_out" in inspect.signature(consultar_overpass_df).parameters:
            elementos = consultar_overpass_df(falhas_out=falhas_subconsultas)
        else:
            elementos = consultar_overpass_df()
        metricas.sucesso_rede = True
        metricas.usou_fallback = False
        metricas.origem_tipo = "live"
        metricas.subconsultas_falhas = falhas_subconsultas
    except Exception as exc:
        logger.warning("Falha ao consultar Overpass API (%s); ativando fallback RNF05.", exc)
        if not permitir_fallback:
            raise
        metricas.sucesso_rede = False
        metricas.usou_fallback = True
        metricas.origem_tipo = "snapshot"
        origem_tipo = "snapshot"

        snapshot_path = ROOT / "dados" / "scraper" / "eventos_osm_brasilia.json"
        if snapshot_path.is_file():
            try:
                dados_snap = json.loads(snapshot_path.read_text(encoding="utf-8"))
                if isinstance(dados_snap, list) and dados_snap:
                    fatia = dados_snap[:limite] if limite else dados_snap
                    for ev in fatia:
                        if not ev.get("categoria_grupo") or not ev.get("subcategoria"):
                            grp, sub = _classificar_snapshot_legado(ev)
                            if not ev.get("categoria_grupo"):
                                ev["categoria_grupo"] = grp
                            if not ev.get("subcategoria"):
                                ev["subcategoria"] = sub
                        ev["data_inicio"] = data_iso
                        ev["data_fim"] = data_iso
                        ev["dia_semana"] = dia_semana
                        ev["coletado_em"] = agora_iso
                        ev["verificado_em"] = agora_iso
                        ev["origem_tipo"] = "snapshot"
                    metricas.total_coletados = len(fatia)
                    metricas.eventos_validos = len(fatia)
                    metricas.duracao_segundos = round(time.perf_counter() - inicio_perf, 3)
                    metricas.distribuicao_ra = dict(Counter(e.get("regiao_administrativa", "Plano Piloto") for e in fatia))
                    metricas.distribuicao_categoria = dict(Counter(e.get("categoria", "Outros") for e in fatia))
                    metricas.distribuicao_grupo = dict(Counter(e.get("categoria_grupo", "outros") for e in fatia))
                    metricas.distribuicao_subcategoria = dict(Counter(e.get("subcategoria", "outros") for e in fatia))
                    return fatia, metricas
            except Exception:
                pass
        elementos = _FALLBACK_OSM_ELEMENTOS

    metricas.total_coletados = len(elementos)
    validos_todos: list[dict[str, Any]] = []
    vistos_id: set[str] = set()
    vistos_nome_endereco: set[tuple[str, str]] = set()

    for el in elementos:
        origem_el = "cache" if el.get("_origem_cache") else origem_tipo
        ev = normalizar_elemento_osm(
            el,
            data_iso=data_iso,
            dia_semana=dia_semana,
            coletado_em=agora_iso,
            origem_tipo=origem_el,
        )
        if not ev:
            metricas.quantidade_descartados += 1
            continue
        id_ev = str(ev["id_evento"]).strip()
        chave_nome = ev["nome_evento"].lower().strip()
        chave_end = str(ev.get("endereco") or "").lower().strip()
        if chave_end in ("", "brasília - df", "brasilia - df"):
            chave_loc = f"{round(float(ev['latitude']), 3)},{round(float(ev['longitude']), 3)}"
        else:
            chave_loc = chave_end
        if id_ev in vistos_id or (chave_nome, chave_loc) in vistos_nome_endereco:
            metricas.total_duplicatas += 1
            metricas.quantidade_descartados += 1
            continue
        vistos_id.add(id_ev)
        vistos_nome_endereco.add((chave_nome, chave_loc))
        validos_todos.append(ev)

    validos = _selecionar_balanceado(validos_todos, limite)
    metricas.eventos_validos = len(validos)
    metricas.duracao_segundos = round(time.perf_counter() - inicio_perf, 3)
    metricas.distribuicao_ra = dict(Counter(e.get("regiao_administrativa", "Plano Piloto") for e in validos))
    metricas.distribuicao_categoria = dict(Counter(e.get("categoria", "Outros") for e in validos))
    metricas.distribuicao_grupo = dict(Counter(e.get("categoria_grupo", "outros") for e in validos))
    metricas.distribuicao_subcategoria = dict(Counter(e.get("subcategoria", "outros") for e in validos))
    return validos, metricas


def _escrever_arquivo_atomico(caminho: Path, conteudo: str, *, encoding: str = "utf-8") -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temp = caminho.with_suffix(f"{caminho.suffix}.tmp.{os.getpid()}")
    try:
        with open(temp, "w", encoding=encoding, newline="") as f:
            f.write(conteudo)
        temp.replace(caminho)
    except Exception:
        if temp.exists():
            temp.unlink(missing_ok=True)
        raise


def _gravar_csv_detalhado(registros: list[dict[str, Any]], caminho: Path) -> Path:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=COLUNAS_OSM_DETALHADAS, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(registros)
    _escrever_arquivo_atomico(caminho, buf.getvalue(), encoding="utf-8-sig")
    return caminho


def salvar_csv_osm(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_osm_brasilia.csv")
    return salvar_csv_eventos(eventos, destino)


def salvar_json_osm(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_osm_brasilia.json")
    return salvar_json_eventos(eventos, destino)


def salvar_metricas_osm(metricas: MetricasOSM, caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_osm_brasilia_metricas.json")
    return salvar_metricas_json(metricas, destino)


def salvar_osm_por_categorias(
    eventos: list[dict[str, Any]],
    pasta_saida: Path | None = None,
    arquivo_agrupado: Path | None = None,
) -> dict[str, Any]:
    """Salva locais divididos por grupo e subcategoria (ex.: gastronomia/bar, cafeteria, pizzaria, fast_food; lojas/...)."""
    base_dir = pasta_saida or (ROOT / "dados" / "scraper" / "osm_categorias")
    agrupado_path = arquivo_agrupado or (ROOT / "dados" / "scraper" / "osm_por_categoria.json")

    arvore: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    por_grupo: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for ev in eventos:
        grupo = str(ev.get("categoria_grupo") or "outros").strip() or "outros"
        sub = str(ev.get("subcategoria") or "geral").strip() or "geral"
        arvore[grupo][sub].append(ev)
        por_grupo[grupo].append(ev)

    arquivos_gerados: list[str] = []
    resumo_contagens: dict[str, dict[str, int]] = {}

    for grupo, subs in sorted(arvore.items()):
        resumo_contagens[grupo] = {}
        # Arquivo consolidado do grupo (ex.: osm_categorias/gastronomia/todos.csv e todos.json)
        _gravar_csv_detalhado(por_grupo[grupo], base_dir / grupo / "todos.csv")
        _escrever_arquivo_atomico(
            base_dir / grupo / "todos.json",
            json.dumps(por_grupo[grupo], ensure_ascii=False, indent=2),
        )
        for sub, itens in sorted(subs.items()):
            resumo_contagens[grupo][sub] = len(itens)
            csv_p = _gravar_csv_detalhado(itens, base_dir / grupo / f"{sub}.csv")
            json_p = base_dir / grupo / f"{sub}.json"
            _escrever_arquivo_atomico(json_p, json.dumps(itens, ensure_ascii=False, indent=2))
            arquivos_gerados.append(str(csv_p))
            arquivos_gerados.append(str(json_p))

    payload_agrupado = {
        "gerado_em": datetime.now(TZ_BRASILIA).isoformat(timespec="seconds"),
        "total_locais": len(eventos),
        "resumo": resumo_contagens,
        "categorias": {g: dict(subs) for g, subs in sorted(arvore.items())},
    }
    _escrever_arquivo_atomico(agrupado_path, json.dumps(payload_agrupado, ensure_ascii=False, indent=2))
    return {
        "arquivo_agrupado": str(agrupado_path),
        "pasta_categorias": str(base_dir),
        "resumo": resumo_contagens,
        "total_arquivos_subcategoria": len(arquivos_gerados),
    }


def despublicar_osm_vencidos_supabase(
    hoje_iso: str | None = None,
    nome_tabela: str = "eventos_brasilia",
) -> int:
    return despublicar_eventos_vencidos_supabase(
        nome_tabela=nome_tabela,
        hoje_iso=hoje_iso,
        fontes_escopo=("osm_overpass",),
        log=logger,
    )


COLUNAS_LOCAIS_OSM_SUPABASE: set[str] = {
    "id_evento", "fonte", "nome_evento", "categoria", "categoria_grupo", "subcategoria",
    "cuisine", "horario_funcionamento", "osm_tag", "telefone", "regiao_administrativa",
    "endereco", "bairro", "latitude", "longitude", "gratuito", "preco_minimo",
    "imagem_url", "url_evento", "publicado", "hash_conteudo", "coletado_em",
    "falhas_ausencia_consecutivas",
}


def sincronizar_supabase_osm(
    eventos: list[dict[str, Any]],
    nome_tabela: str = "locais_osm",
    lote_tamanho: int = 100,
    despublicar_vencidos: bool = True,
) -> int:
    if nome_tabela != "locais_osm":
        return sincronizar_supabase_eventos(
            eventos,
            nome_tabela=nome_tabela,
            lote_tamanho=lote_tamanho,
            despublicar_vencidos=despublicar_vencidos,
            fontes_escopo=("osm_overpass",),
            log=logger,
        )
    if not eventos:
        return 0
    if httpx is None:
        raise RuntimeError("httpx não disponível para sincronizar locais_osm no Supabase.")
    supabase_url = os.environ.get("SUPABASE_URL") or os.environ.get("VITE_SUPABASE_URL")
    supabase_key = (
        os.environ.get("SUPABASE_SECRET_KEY")
        or os.environ.get("SUPABASE_SERVICE_KEY")
        or os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
        or os.environ.get("SUPABASE_ANON_KEY")
        or os.environ.get("SUPABASE_PUBLISHABLE_KEY")
    )
    if not supabase_url or not supabase_key:
        raise RuntimeError("Credenciais do Supabase (SUPABASE_URL / SUPABASE_SERVICE_KEY) não configuradas.")

    endpoint = f"{supabase_url.rstrip('/')}/rest/v1/locais_osm?on_conflict=id_evento"
    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates",
    }
    eventos_ao_vivo = [ev for ev in eventos if ev.get("origem_tipo") != "cache"]
    if not eventos_ao_vivo:
        return 0
    eventos_validos, _ = validar_lote_antes_upsert(eventos_ao_vivo, modo="osm")
    if not eventos_validos:
        return 0
    preparados = [
        {**{k: v for k, v in ev.items() if k in COLUNAS_LOCAIS_OSM_SUPABASE}, "falhas_ausencia_consecutivas": 0}
        for ev in eventos_validos
    ]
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


def despublicar_osm_ausentes_supabase(
    ids_ativos: set[str],
    *,
    usou_fallback: bool,
    min_ativos: int = 1000,
) -> dict[str, int]:
    """Incrementa ausências consecutivas (com paginação e PATCH em lote) e despublica após 3 ausências."""
    if usou_fallback or len(ids_ativos) < min_ativos or httpx is None:
        return {"incrementados": 0, "despublicados": 0}
    supabase_url = os.environ.get("SUPABASE_URL") or os.environ.get("VITE_SUPABASE_URL")
    supabase_key = (
        os.environ.get("SUPABASE_SECRET_KEY")
        or os.environ.get("SUPABASE_SERVICE_KEY")
        or os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    )
    if not supabase_url or not supabase_key:
        return {"incrementados": 0, "despublicados": 0}

    base = supabase_url.rstrip("/")
    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Content-Type": "application/json",
    }
    por_faltas: dict[int, list[str]] = defaultdict(list)
    page_size = 1000
    offset = 0

    with httpx.Client(timeout=20.0) as client:
        while offset < 20000:
            resp = client.get(
                f"{base}/rest/v1/locais_osm",
                params={
                    "select": "id_evento,falhas_ausencia_consecutivas",
                    "publicado": "eq.true",
                    "order": "id_evento.asc",
                    "limit": str(page_size),
                    "offset": str(offset),
                },
                headers=headers,
            )
            if resp.status_code != 200:
                return {"incrementados": 0, "despublicados": 0}
            rows = resp.json()
            if not isinstance(rows, list) or not rows:
                break
            for row in rows:
                id_ev = row.get("id_evento")
                if not id_ev or id_ev in ids_ativos:
                    continue
                faltas = int(row.get("falhas_ausencia_consecutivas") or 0) + 1
                por_faltas[faltas].append(id_ev)
            if len(rows) < page_size:
                break
            offset += len(rows)

        incrementados = 0
        despublicados = 0
        for faltas, ids_lote in por_faltas.items():
            patch: dict[str, Any] = {"falhas_ausencia_consecutivas": faltas}
            if faltas >= 3:
                patch["publicado"] = False
            for i in range(0, len(ids_lote), 100):
                fatia = ids_lote[i : i + 100]
                filtro_in = ",".join(fatia)
                r_patch = client.patch(
                    f"{base}/rest/v1/locais_osm",
                    params={"id_evento": f"in.({filtro_in})"},
                    json=patch,
                    headers=headers,
                )
                if r_patch.status_code in (200, 204):
                    incrementados += len(fatia)
                    if faltas >= 3:
                        despublicados += len(fatia)

    return {"incrementados": incrementados, "despublicados": despublicados}


def main() -> int:
    parser = argparse.ArgumentParser(description="Coletor Overpass API (OpenStreetMap) de locais do DF.")
    parser.add_argument("--limite", type=int, default=0, help="Máximo de locais a coletar (0 = sem limite, padrão: 0).")
    parser.add_argument("--sem-supabase", action="store_true", help="Não sincroniza com o Supabase.")
    parser.add_argument("--salvar-metricas", action="store_true", help="Grava arquivo de métricas.")
    parser.add_argument("--verbose", action="store_true", help="Log detalhado.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    eventos, metricas = coletar_eventos_osm_com_metricas(limite=args.limite)
    p_csv = salvar_csv_osm(eventos)
    p_json = salvar_json_osm(eventos)
    div = salvar_osm_por_categorias(eventos)
    logger.info("OSM Overpass salvou %d locais em %s e %s", len(eventos), p_csv, p_json)
    logger.info("Divisão por categorias salva em %s (%s)", div["pasta_categorias"], div["resumo"])

    if not args.sem_supabase:
        try:
            qtd = sincronizar_supabase_osm(eventos)
        except Exception as exc:
            logger.error("Falha ao sincronizar locais OSM no Supabase: %s", exc)
            if args.salvar_metricas:
                salvar_metricas_osm(metricas)
            return 1
        if eventos and qtd == 0:
            logger.error("Sincronização com Supabase gravou 0 de %d locais OSM.", len(eventos))
            if args.salvar_metricas:
                salvar_metricas_osm(metricas)
            return 1
        logger.info("Sincronizados %d locais OSM no Supabase.", qtd)

        res_aus = despublicar_osm_ausentes_supabase(
            {e["id_evento"] for e in eventos},
            usou_fallback=metricas.usou_fallback or bool(metricas.subconsultas_falhas),
        )
        metricas.ausencias_incrementadas = res_aus["incrementados"]
        metricas.despublicados_ausencia = res_aus["despublicados"]

    if args.salvar_metricas:
        salvar_metricas_osm(metricas)

    return 0


if __name__ == "__main__":
    sys.exit(main())
