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
import json
import logging
import math
import sys
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dados.scraper._common import (  # noqa: E402
    COLUNAS_EVENTOS,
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
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
)
DF_BBOX = (-16.08, -48.29, -15.50, -47.30)  # (south, west, north, east)

OVERPASS_QUERY_DF = f"""
[out:json][timeout:25];
(
  node["amenity"~"^(bar|pub|cafe|theatre|cinema|nightclub)$"]["name"]{DF_BBOX};
  way["amenity"~"^(bar|pub|cafe|theatre|cinema|nightclub)$"]["name"]{DF_BBOX};
  node["leisure"="park"]["name"]{DF_BBOX};
  way["leisure"="park"]["name"]{DF_BBOX};
);
out center tags;
""".strip()

_IMAGEM_POR_CATEGORIA: dict[str, str] = {
    "Bares, Pubs e Vida Noturna": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
    "Gastronomia, Lazer e Feiras": "https://images.unsplash.com/photo-1495474472287-4d71bcdd2085?w=800&q=80",
    "Teatro e Artes Cênicas": "https://images.unsplash.com/photo-1503095396549-807759245b35?w=800&q=80",
    "Cinema e Audiovisual": "https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=800&q=80",
    "Ecoturismo & Natureza Ativa": "https://images.unsplash.com/photo-1441974231531-c6227db76b6e?w=800&q=80",
}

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


def _mapear_categoria_osm(tags: dict[str, Any]) -> tuple[str, str, str]:
    """Retorna (categoria, hora_inicio_padrao, hora_fim_padrao)."""
    amenity = str(tags.get("amenity", "")).lower()
    leisure = str(tags.get("leisure", "")).lower()
    if amenity in ("bar", "pub", "nightclub"):
        return "Bares, Pubs e Vida Noturna", "18:00", "01:00"
    if amenity == "cafe":
        return "Gastronomia, Lazer e Feiras", "09:00", "20:00"
    if amenity == "theatre":
        return "Teatro e Artes Cênicas", "19:00", "22:00"
    if amenity == "cinema":
        return "Cinema e Audiovisual", "14:00", "22:30"
    if leisure == "park":
        return "Ecoturismo & Natureza Ativa", "07:00", "18:00"
    return "Eventos Culturais", "10:00", "20:00"


def normalizar_elemento_osm(
    el: dict[str, Any],
    *,
    data_iso: str,
    dia_semana: str,
    coletado_em: str,
    origem_tipo: str = "live",
) -> dict[str, Any] | None:
    """Converte um elemento bruto do Overpass JSON para o contrato `COLUNAS_EVENTOS`."""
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
    if not (-16.2 <= lat_f <= -15.4 and -48.5 <= lon_f <= -47.2):
        return None

    categoria, h_ini, h_fim = _mapear_categoria_osm(tags)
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
        "preco_minimo": 0.0,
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


def consultar_overpass_df(timeout: float = 20.0) -> list[dict[str, Any]]:
    """Executa a query Overpass QL na API pública do OpenStreetMap com mirrors de redundância."""
    if httpx is None:
        raise RuntimeError("httpx não instalado para consultar Overpass API.")
    headers = {"User-Agent": "BSBora-DataPipeline/1.0 (https://github.com/aleesousa/BsBora)"}
    ultimo_erro: Exception | None = None
    with httpx.Client(timeout=timeout) as client:
        for endpoint in OVERPASS_ENDPOINTS:
            try:
                resp = client.post(endpoint, data={"data": OVERPASS_QUERY_DF}, headers=headers)
                resp.raise_for_status()
                payload = resp.json()
                elementos = payload.get("elements", [])
                return elementos if isinstance(elementos, list) else []
            except Exception as exc:
                ultimo_erro = exc
                logger.debug("Mirror Overpass falhou (%s): %s", endpoint, exc)
                continue
    raise RuntimeError(f"Todos os endpoints Overpass falharam: {ultimo_erro}")


def coletar_eventos_osm_com_metricas(
    *,
    permitir_fallback: bool = True,
    limite: int = 120,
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

    try:
        elementos = consultar_overpass_df()
        metricas.sucesso_rede = True
        metricas.usou_fallback = False
        metricas.origem_tipo = "live"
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
                    # Atualiza datas dinâmicas no snapshot para manter vigência
                    for ev in dados_snap[:limite]:
                        ev["data_inicio"] = data_iso
                        ev["data_fim"] = data_iso
                        ev["dia_semana"] = dia_semana
                        ev["coletado_em"] = agora_iso
                        ev["verificado_em"] = agora_iso
                        ev["origem_tipo"] = "snapshot"
                    metricas.total_coletados = len(dados_snap[:limite])
                    metricas.eventos_validos = len(dados_snap[:limite])
                    metricas.duracao_segundos = round(time.perf_counter() - inicio_perf, 3)
                    metricas.distribuicao_ra = dict(Counter(e.get("regiao_administrativa", "Plano Piloto") for e in dados_snap[:limite]))
                    metricas.distribuicao_categoria = dict(Counter(e.get("categoria", "Outros") for e in dados_snap[:limite]))
                    return dados_snap[:limite], metricas
            except Exception:
                pass
        elementos = _FALLBACK_OSM_ELEMENTOS

    metricas.total_coletados = len(elementos)
    validos: list[dict[str, Any]] = []
    vistos_nome: set[str] = set()

    for el in elementos:
        ev = normalizar_elemento_osm(
            el,
            data_iso=data_iso,
            dia_semana=dia_semana,
            coletado_em=agora_iso,
            origem_tipo=origem_tipo,
        )
        if not ev:
            metricas.quantidade_descartados += 1
            continue
        chave_nome = ev["nome_evento"].lower().strip()
        if chave_nome in vistos_nome:
            metricas.total_duplicatas += 1
            metricas.quantidade_descartados += 1
            continue
        vistos_nome.add(chave_nome)
        validos.append(ev)
        if limite and len(validos) >= limite:
            break

    metricas.eventos_validos = len(validos)
    metricas.duracao_segundos = round(time.perf_counter() - inicio_perf, 3)
    metricas.distribuicao_ra = dict(Counter(e.get("regiao_administrativa", "Plano Piloto") for e in validos))
    metricas.distribuicao_categoria = dict(Counter(e.get("categoria", "Outros") for e in validos))
    return validos, metricas


def salvar_csv_osm(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_osm_brasilia.csv")
    return salvar_csv_eventos(eventos, destino)


def salvar_json_osm(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_osm_brasilia.json")
    return salvar_json_eventos(eventos, destino)


def salvar_metricas_osm(metricas: MetricasOSM, caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_osm_brasilia_metricas.json")
    return salvar_metricas_json(metricas, destino)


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


def sincronizar_supabase_osm(
    eventos: list[dict[str, Any]],
    nome_tabela: str = "eventos_brasilia",
    lote_tamanho: int = 50,
    despublicar_vencidos: bool = True,
) -> int:
    return sincronizar_supabase_eventos(
        eventos,
        nome_tabela=nome_tabela,
        lote_tamanho=lote_tamanho,
        despublicar_vencidos=despublicar_vencidos,
        fontes_escopo=("osm_overpass",),
        log=logger,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Coletor Overpass API (OpenStreetMap) de locais do DF.")
    parser.add_argument("--limite", type=int, default=120, help="Máximo de locais a coletar (padrão: 120).")
    parser.add_argument("--sem-supabase", action="store_true", help="Não sincroniza com o Supabase.")
    parser.add_argument("--salvar-metricas", action="store_true", help="Grava arquivo de métricas.")
    parser.add_argument("--verbose", action="store_true", help="Log detalhado.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    eventos, metricas = coletar_eventos_osm_com_metricas(limite=args.limite)
    p_csv = salvar_csv_osm(eventos)
    p_json = salvar_json_osm(eventos)
    logger.info("OSM Overpass salvou %d locais em %s e %s", len(eventos), p_csv, p_json)

    if args.salvar_metricas:
        salvar_metricas_osm(metricas)

    if not args.sem_supabase:
        qtd = sincronizar_supabase_osm(eventos)
        logger.info("Sincronizados %d locais OSM no Supabase.", qtd)

    return 0


if __name__ == "__main__":
    sys.exit(main())
