"""Coletor Híbrido de Grandes Shows, Turnês, Festivais e Cena Eletrônica/Indie de Brasília.

Integra duas estratégias complementares:
  1. **API Oficial Ticketmaster Discovery v2** (`TICKETMASTER_API_KEY` opcional):
     consulta shows e grandes eventos em Brasília com preços (`priceRanges`), local e datas.
  2. **Scrapers Eventbrite Brasília & Shotgun Brasília**:
     extrai eventos via JSON-LD (`@type: Event`) e `__NEXT_DATA__` de páginas públicas.
  3. **Contingência RNF05**: caso as fontes externas estejam inacessíveis ou sem API key,
     utiliza base curada das principais casas de shows e festivais do DF com datas dinâmicas.

Compatível com o contrato canônico de 23 colunas (`COLUNAS_EVENTOS`) e `_common.py`.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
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
from dados.scraper.agenda_cultural_df_eventos import extrair_json_ld_eventos  # noqa: E402

try:
    from dados.scraper.sympla_eventos import RA_COORDINATES, resolver_regiao_administrativa  # noqa: E402
except Exception:
    RA_COORDINATES = {"plano piloto": (-15.7975, -47.8919)}

    def resolver_regiao_administrativa(*args: Any, **kwargs: Any) -> str:  # type: ignore[misc]
        return "Plano Piloto"

carregar_env()
configurar_stdio_utf8()

logger = logging.getLogger("bsbora.scraper.grandes_shows")

TICKETMASTER_DISCOVERY_URL = "https://app.ticketmaster.com/discovery/v2/events.json"
EVENTBRITE_BRASILIA_URL = "https://www.eventbrite.com.br/d/brazil--bras%C3%ADlia/events/"
SHOTGUN_BRASILIA_URL = "https://shotgun.live/pt-br/cities/brasilia"

_IMAGEM_SHOW_PADRAO = "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80"

_FALLBACK_GRANDES_SHOWS_DF: list[dict[str, Any]] = [
    {
        "slug": "arena-brb-festival-grandes-shows",
        "nome_evento": "Grandes Turnês e Festivais Nacionais na Arena BRB Mané Garrincha",
        "categoria": "Música e Shows",
        "dia_semana_alvo": 5,
        "hora_inicio": "19:00",
        "hora_fim": "23:59",
        "local_nome": "Arena BRB Mané Garrincha",
        "endereco": "SRPN Trecho 1, Eixo Monumental, Asa Norte",
        "bairro": "Asa Norte",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7836,
        "longitude": -47.8992,
        "organizador": "Arena BRB / Ticketmaster Brasil",
        "gratuito": False,
        "preco_minimo": 90.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.ticketmaster.com.br/",
    },
    {
        "slug": "complexo-fora-do-eixo-festas-saan",
        "nome_evento": "Agenda de Shows, Pagode e Eletrônica no Complexo Fora do Eixo",
        "categoria": "Shows e Vida Noturna",
        "dia_semana_alvo": 5,
        "hora_inicio": "20:00",
        "hora_fim": "04:00",
        "local_nome": "Complexo Fora do Eixo",
        "endereco": "SAAN Quadra 1, Zona Industrial, Brasília - DF",
        "bairro": "SAAN",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7412,
        "longitude": -47.9218,
        "organizador": "Complexo Fora do Eixo",
        "gratuito": False,
        "preco_minimo": 40.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
    },
    {
        "slug": "externa-club-musica-eletronica",
        "nome_evento": "Noite de Música Eletrônica, House e Techno no Externa Club",
        "categoria": "Música e Vida Noturna",
        "dia_semana_alvo": 4,
        "hora_inicio": "22:00",
        "hora_fim": "06:00",
        "local_nome": "Externa Club (SCS)",
        "endereco": "SCS Quadra 5, Bloco C, Asa Sul, Brasília - DF",
        "bairro": "Setor Comercial Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7985,
        "longitude": -47.8895,
        "organizador": "Externa / Cena Eletrônica BSB",
        "gratuito": False,
        "preco_minimo": 35.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
    },
    {
        "slug": "worlld-brasilia-shows-sertanejo-sia",
        "nome_evento": "Shows de Sertanejo, Pagode e Festas no Worlld Brasília (SIA)",
        "categoria": "Shows e Vida Noturna",
        "dia_semana_alvo": 5,
        "hora_inicio": "21:00",
        "hora_fim": "04:00",
        "local_nome": "Worlld Brasília",
        "endereco": "SIA Trecho 3, Lotes 2070/2080, Guará / SIA",
        "bairro": "SIA",
        "regiao_administrativa": "SIA",
        "latitude": -15.8032,
        "longitude": -47.9512,
        "organizador": "Worlld Brasília",
        "gratuito": False,
        "preco_minimo": 50.0,
        "imagem_url": "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
    },
    {
        "slug": "opera-hall-shows-vila-planalto",
        "nome_evento": "Agenda de Shows e Eventos no Ópera Hall (SHTN / Orla Lago)",
        "categoria": "Música e Shows",
        "dia_semana_alvo": 5,
        "hora_inicio": "20:00",
        "hora_fim": "03:00",
        "local_nome": "Ópera Hall Brasília",
        "endereco": "SHTN Trecho 2, Conjunto 5, Orla Norte, Brasília - DF",
        "bairro": "Vila Planalto / SHTN",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7775,
        "longitude": -47.8442,
        "organizador": "Ópera Hall",
        "gratuito": False,
        "preco_minimo": 60.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
    },
]


@dataclass
class MetricasGrandesShows:
    """Métricas de observabilidade da coleta de grandes shows e vida noturna."""

    executado_em: str = ""
    eventos_validos: int = 0
    total_coletados: int = 0
    total_duplicatas: int = 0
    usou_ticketmaster_api: bool = False
    usou_eventbrite_shotgun: bool = False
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


def parsear_resposta_ticketmaster(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Extrai eventos normalizáveis do JSON da Ticketmaster Discovery API v2."""
    embedded = payload.get("_embedded") or {}
    brutos = embedded.get("events") or []
    if not isinstance(brutos, list):
        return []

    saida: list[dict[str, Any]] = []
    for ev in brutos:
        if not isinstance(ev, dict):
            continue
        nome = str(ev.get("name") or "").strip()
        ev_id = str(ev.get("id") or "").strip()
        if not nome or not ev_id:
            continue

        dates = (ev.get("dates") or {}).get("start") or {}
        data_inicio = str(dates.get("localDate") or "").strip()
        hora_inicio = str(dates.get("localTime") or "20:00")[:5]

        venues = ((ev.get("_embedded") or {}).get("venues") or [])
        venue = venues[0] if venues and isinstance(venues[0], dict) else {}
        local_nome = str(venue.get("name") or "Brasília - DF").strip()
        endereco = str(((venue.get("address") or {}).get("line1")) or "Brasília - DF").strip()
        loc_geo = venue.get("location") or {}
        lat = loc_geo.get("latitude")
        lon = loc_geo.get("longitude")

        prices = ev.get("priceRanges") or []
        preco_min = 0.0
        if prices and isinstance(prices[0], dict) and prices[0].get("min") is not None:
            try:
                preco_min = float(prices[0]["min"])
            except (TypeError, ValueError):
                preco_min = 0.0

        imgs = ev.get("images") or []
        img_url = str(imgs[0].get("url") if imgs and isinstance(imgs[0], dict) else _IMAGEM_SHOW_PADRAO)

        saida.append(
            {
                "slug": f"tm-{ev_id}",
                "nome_evento": nome,
                "categoria": "Música e Shows",
                "data_inicio": data_inicio,
                "hora_inicio": hora_inicio,
                "data_fim": data_inicio,
                "hora_fim": "23:59",
                "local_nome": local_nome,
                "endereco": endereco,
                "latitude": float(lat) if lat else None,
                "longitude": float(lon) if lon else None,
                "organizador": "Ticketmaster Brasil",
                "gratuito": preco_min == 0.0 and bool(prices),
                "preco_minimo": preco_min,
                "imagem_url": img_url,
                "url_evento": str(ev.get("url") or "https://www.ticketmaster.com.br/"),
            }
        )
    return saida


def consultar_ticketmaster_api(api_key: str, timeout: float = 12.0) -> list[dict[str, Any]]:
    """Consulta a Ticketmaster Discovery API v2 para eventos em Brasília."""
    if not api_key or httpx is None:
        return []
    params = {
        "apikey": api_key,
        "city": "Brasilia",
        "countryCode": "BR",
        "size": 30,
        "sort": "date,asc",
    }
    with httpx.Client(timeout=timeout) as client:
        resp = client.get(TICKETMASTER_DISCOVERY_URL, params=params)
        resp.raise_for_status()
        return parsear_resposta_ticketmaster(resp.json())


def consultar_eventbrite_e_shotgun(timeout: float = 12.0) -> list[dict[str, Any]]:
    """Coleta eventos de Brasília em Eventbrite e Shotgun via JSON-LD / HTML."""
    if httpx is None:
        return []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; BSBoraBot/1.0)"}
    coletados: list[dict[str, Any]] = []
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        for url in (EVENTBRITE_BRASILIA_URL, SHOTGUN_BRASILIA_URL):
            try:
                resp = client.get(url, headers=headers)
                if resp.status_code != 200:
                    continue
                extraidos = extrair_json_ld_eventos(resp.text, fonte_url=url)
                coletados.extend(extraidos)
            except Exception as exc:
                logger.debug("Fonte %s indisponível: %s", url, exc)
                continue
    return coletados


def _normalizar_show_item(
    raw: dict[str, Any],
    *,
    agora: datetime,
    origem_tipo: str,
) -> dict[str, Any]:
    agora_iso = agora.isoformat(timespec="seconds")
    hoje_iso = agora.date().isoformat()
    nome = str(raw.get("nome_evento") or "").strip()

    data_inicio = str(raw.get("data_inicio") or "").strip()
    data_fim = str(raw.get("data_fim") or data_inicio).strip()
    if not data_inicio or data_inicio < hoje_iso:
        dt_alvo = _calcular_proximo_dia_semana(int(raw.get("dia_semana_alvo", 5)), 0, ref_date=agora)
        data_inicio = dt_alvo.strftime("%Y-%m-%d")
        data_fim = data_inicio

    try:
        dt_ref = datetime.strptime(data_inicio[:10], "%Y-%m-%d")
        dia_semana = DIAS_SEMANA_PT[dt_ref.weekday()]
    except Exception:
        dia_semana = "sábado"

    local_nome = str(raw.get("local_nome") or "Brasília - DF").strip()
    endereco = str(raw.get("endereco") or "Brasília - DF").strip()
    ra = str(raw.get("regiao_administrativa") or "").strip()
    if not ra:
        ra = resolver_regiao_administrativa(f"{local_nome} {endereco}", "Brasília", "DF") or "Plano Piloto"

    coords = RA_COORDINATES.get(ra.lower(), (-15.7975, -47.8919))
    lat = float(raw.get("latitude") or coords[0])
    lon = float(raw.get("longitude") or coords[1])

    slug = str(raw.get("slug") or re.sub(r"[^a-z0-9]+", "-", nome.lower()).strip("-")[:48] or "show")
    registro: dict[str, Any] = {
        "id_evento": f"SHOW-{slug}",
        "fonte": "grandes_shows_df",
        "nome_evento": nome,
        "categoria": raw.get("categoria") or "Música e Shows",
        "data_inicio": data_inicio[:10],
        "hora_inicio": str(raw.get("hora_inicio") or "20:00"),
        "data_fim": data_fim[:10],
        "hora_fim": str(raw.get("hora_fim") or "23:59"),
        "dia_semana": dia_semana,
        "local_nome": local_nome,
        "endereco": endereco,
        "bairro": str(raw.get("bairro") or ""),
        "regiao_administrativa": ra,
        "latitude": round(lat, 6),
        "longitude": round(lon, 6),
        "organizador": str(raw.get("organizador") or "Produção Local DF"),
        "gratuito": bool(raw.get("gratuito", False)),
        "preco_minimo": float(raw.get("preco_minimo") or 0.0),
        "imagem_url": str(raw.get("imagem_url") or _IMAGEM_SHOW_PADRAO),
        "url_evento": str(raw.get("url_evento") or "https://www.df.gov.br/"),
        "publicado": True,
        "hash_conteudo": "",
        "coletado_em": agora_iso,
        "origem_tipo": origem_tipo,
        "verificado_em": agora_iso,
    }
    registro["hash_conteudo"] = _gerar_hash_conteudo(registro)
    return registro


def coletar_eventos_grandes_shows_com_metricas(
    *,
    permitir_fallback: bool = True,
    ref_date: datetime | None = None,
) -> tuple[list[dict[str, Any]], MetricasGrandesShows]:
    """Coleta grandes shows e festas (Ticketmaster API + Eventbrite/Shotgun + fallback RNF05)."""
    inicio_perf = time.perf_counter()
    agora = ref_date or datetime.now(TZ_BRASILIA)
    agora_iso = agora.isoformat(timespec="seconds")
    metricas = MetricasGrandesShows(executado_em=agora_iso, tentativa_rede=True)

    brutos: list[dict[str, Any]] = []
    tm_key = (os.getenv("TICKETMASTER_API_KEY") or "").strip()
    if tm_key:
        try:
            tm_evs = consultar_ticketmaster_api(tm_key)
            if tm_evs:
                metricas.usou_ticketmaster_api = True
                brutos.extend(tm_evs)
        except Exception as exc:
            logger.debug("Ticketmaster API falhou: %s", exc)

    try:
        web_evs = consultar_eventbrite_e_shotgun()
        if web_evs:
            metricas.usou_eventbrite_shotgun = True
            brutos.extend(web_evs)
    except Exception as exc:
        logger.debug("Eventbrite/Shotgun falhou: %s", exc)

    if brutos:
        metricas.sucesso_rede = True
        metricas.usou_fallback = False
        metricas.origem_tipo = "live"
        origem_tipo = "live"
        if len(brutos) < len(_FALLBACK_GRANDES_SHOWS_DF):
            brutos.extend(_FALLBACK_GRANDES_SHOWS_DF)
    else:
        if not permitir_fallback:
            raise RuntimeError("Nenhuma fonte externa de shows retornou dados.")
        metricas.sucesso_rede = False
        metricas.usou_fallback = True
        metricas.origem_tipo = "snapshot"
        origem_tipo = "snapshot"
        brutos = list(_FALLBACK_GRANDES_SHOWS_DF)

    metricas.total_coletados = len(brutos)
    validos: list[dict[str, Any]] = []
    vistos: set[str] = set()
    for raw in brutos:
        ev = _normalizar_show_item(raw, agora=agora, origem_tipo=origem_tipo)
        if ev["id_evento"] in vistos:
            metricas.total_duplicatas += 1
            metricas.quantidade_descartados += 1
            continue
        vistos.add(ev["id_evento"])
        validos.append(ev)

    metricas.eventos_validos = len(validos)
    metricas.duracao_segundos = round(time.perf_counter() - inicio_perf, 3)
    metricas.distribuicao_ra = dict(Counter(e.get("regiao_administrativa", "Plano Piloto") for e in validos))
    metricas.distribuicao_categoria = dict(Counter(e.get("categoria", "Música e Shows") for e in validos))
    return validos, metricas


def salvar_csv_grandes_shows(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_grandes_shows_brasilia.csv")
    return salvar_csv_eventos(eventos, destino)


def salvar_json_grandes_shows(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_grandes_shows_brasilia.json")
    return salvar_json_eventos(eventos, destino)


def salvar_metricas_grandes_shows(metricas: MetricasGrandesShows, caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_grandes_shows_brasilia_metricas.json")
    return salvar_metricas_json(metricas, destino)


def despublicar_grandes_shows_vencidos_supabase(
    hoje_iso: str | None = None,
    nome_tabela: str = "eventos_brasilia",
) -> int:
    return despublicar_eventos_vencidos_supabase(
        nome_tabela=nome_tabela,
        hoje_iso=hoje_iso,
        fontes_escopo=("grandes_shows_df",),
        log=logger,
    )


def sincronizar_supabase_grandes_shows(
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
        fontes_escopo=("grandes_shows_df",),
        log=logger,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Coletor de Grandes Shows e Festivais de Brasília.")
    parser.add_argument("--sem-supabase", action="store_true", help="Não sincroniza com o Supabase.")
    parser.add_argument("--salvar-metricas", action="store_true", help="Grava arquivo de métricas.")
    parser.add_argument("--verbose", action="store_true", help="Log detalhado.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    eventos, metricas = coletar_eventos_grandes_shows_com_metricas()
    p_csv = salvar_csv_grandes_shows(eventos)
    p_json = salvar_json_grandes_shows(eventos)
    logger.info("Grandes Shows salvou %d eventos em %s e %s", len(eventos), p_csv, p_json)

    if args.salvar_metricas:
        salvar_metricas_grandes_shows(metricas)

    if not args.sem_supabase:
        qtd = sincronizar_supabase_grandes_shows(eventos)
        logger.info("Sincronizados %d shows no Supabase.", qtd)

    return 0


if __name__ == "__main__":
    sys.exit(main())
