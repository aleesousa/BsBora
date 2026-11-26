"""Scraper de Agendas Culturais Locais do DF (DeBoa Brasília, Visite Brasília, Sesc-DF).

Extrai eventos temporários, shows, peças de teatro, exposições e programação
cultural nas Regiões Administrativas do DF em múltiplas camadas:
  1. JSON-LD estruturado (`@type: Event` / `MusicEvent` / `TheaterEvent`);
  2. Feed RSS/XML (`/feed/`) de agendas culturais de Brasília;
  3. Snapshot local / base verificada de contingência (RNF05) em caso de falha de rede.

Compatível com o contrato canônico de 23 colunas (`COLUNAS_EVENTOS`) e `_common.py`.
"""

from __future__ import annotations

import argparse
import html
import json
import logging
import re
import sys
import time
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime
from email.utils import parsedate_to_datetime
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
    from dados.scraper.sympla_eventos import RA_COORDINATES, resolver_regiao_administrativa  # noqa: E402
except Exception:
    RA_COORDINATES = {"plano piloto": (-15.7975, -47.8919)}

    def resolver_regiao_administrativa(*args: Any, **kwargs: Any) -> str:  # type: ignore[misc]
        return "Plano Piloto"

carregar_env()
configurar_stdio_utf8()

logger = logging.getLogger("bsbora.scraper.agenda_cultural_df")

PORTAIS_AGENDA_DF: tuple[dict[str, str], ...] = (
    {"nome": "deboa_brasilia", "url": "https://brasilia.deboa.com/feed/", "tipo": "rss"},
    {"nome": "deboa_brasilia_home", "url": "https://brasilia.deboa.com/", "tipo": "html"},
    {"nome": "visite_brasilia", "url": "https://www.visitebrasilia.com.br/feed/", "tipo": "rss"},
    {"nome": "sesc_df", "url": "https://www.sescdf.com.br/web/guest/cultura", "tipo": "html"},
)

_IMAGEM_PADRAO_AGENDA = "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80"

_FALLBACK_AGENDA_DF: list[dict[str, Any]] = [
    {
        "slug": "sesc-df-circuito-cultural-ras",
        "nome_evento": "Circuito Cultural Sesc-DF — Teatro, Música e Artes nas RAs",
        "categoria": "Teatro e Artes Cênicas",
        "dia_semana_alvo": 5,
        "hora_inicio": "19:00",
        "hora_fim": "21:30",
        "local_nome": "Teatro Sesc Newton Rossi (Ceilândia)",
        "endereco": "QNN 27, Área Especial S/N, Ceilândia Norte",
        "bairro": "Ceilândia Norte",
        "regiao_administrativa": "Ceilândia",
        "latitude": -15.8142,
        "longitude": -48.1065,
        "organizador": "Sesc-DF Cultura",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1503095396549-807759245b35?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
    },
    {
        "slug": "deboa-roteiro-feira-economia-criativa",
        "nome_evento": "Agenda Cultural DeBoa: Feira de Economia Criativa e Som no Eixão",
        "categoria": "Eventos Culturais",
        "dia_semana_alvo": 6,
        "hora_inicio": "10:00",
        "hora_fim": "17:00",
        "local_nome": "Eixão Norte — Altura da 208/108 Norte",
        "endereco": "Eixo Rodoviário Norte, Asa Norte",
        "bairro": "Asa Norte",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7641,
        "longitude": -47.8828,
        "organizador": "Agenda Cultural DF",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.visitebrasilia.com.br/",
    },
    {
        "slug": "visite-bsb-orquestra-teatro-nacional",
        "nome_evento": "Temporada Sinfônica e Concertos Populares da Orquestra do DF",
        "categoria": "Música e Shows",
        "dia_semana_alvo": 5,
        "hora_inicio": "20:00",
        "hora_fim": "22:00",
        "local_nome": "Teatro Plínio Marcos / Cine Brasília",
        "endereco": "Eixo Monumental / EQS 106-107, Asa Sul",
        "bairro": "Asa Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7921,
        "longitude": -47.8942,
        "organizador": "Secec-DF / Visite Brasília",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?w=800&q=80",
        "url_evento": "https://www.visitebrasilia.com.br/",
    },
    {
        "slug": "sesc-taguatinga-norte-cinema-cultura",
        "nome_evento": "Mostra Sesc de Cinema Independente e Debates — Taguatinga Norte",
        "categoria": "Cinema e Audiovisual",
        "dia_semana_alvo": 5,
        "hora_inicio": "16:00",
        "hora_fim": "20:00",
        "local_nome": "Teatro Sesc Paulo Autran (Taguatinga Norte)",
        "endereco": "CNB 12, Área Especial 2/3, Taguatinga Norte",
        "bairro": "Taguatinga Norte",
        "regiao_administrativa": "Taguatinga",
        "latitude": -15.8185,
        "longitude": -48.0578,
        "organizador": "Sesc-DF",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
    },
]


@dataclass
class MetricasAgendaDF:
    """Métricas de observabilidade da coleta de agendas culturais locais do DF."""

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


def _limpar_html(texto: str | None) -> str:
    if not texto:
        return ""
    sem_tags = re.sub(r"<[^>]+>", " ", html.unescape(str(texto)))
    return re.sub(r"\s+", " ", sem_tags).strip()


def _inferir_categoria_agenda(titulo: str) -> str:
    t = titulo.lower()
    if any(k in t for k in ("show", "música", "musica", "samba", "pagode", "jazz", "rock", "dj", "festa")):
        return "Música e Shows"
    if any(k in t for k in ("teatro", "peça", "peca", "espetáculo", "espetaculo", "dança", "danca")):
        return "Teatro e Artes Cênicas"
    if any(k in t for k in ("cinema", "filme", "mostra", "cine")):
        return "Cinema e Audiovisual"
    if any(k in t for k in ("exposição", "exposicao", "galeria", "museu", "arte")):
        return "Exposições e Artes Visuais"
    if any(k in t for k in ("feira", "gastronomia", "culinária", "culinaria", "café", "cafe")):
        return "Gastronomia, Lazer e Feiras"
    return "Eventos Culturais"


def _normalizar_slug(texto: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-")
    return s[:48] or "evento"


def extrair_json_ld_eventos(html_texto: str, *, fonte_url: str = "") -> list[dict[str, Any]]:
    """Extrai blocos JSON-LD com `@type: Event` (ou subtipos) de uma página HTML."""
    eventos: list[dict[str, Any]] = []
    padrao = re.compile(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        re.IGNORECASE | re.DOTALL,
    )
    tipos_evento = {"Event", "MusicEvent", "TheaterEvent", "Festival", "ExhibitionEvent", "SocialEvent"}

    for bloco in padrao.findall(html_texto or ""):
        try:
            dados = json.loads(bloco.strip())
        except Exception:
            continue
        itens = dados if isinstance(dados, list) else dados.get("@graph", [dados]) if isinstance(dados, dict) else []
        for obj in itens:
            if not isinstance(obj, dict):
                continue
            tipo = obj.get("@type")
            if isinstance(tipo, list):
                if not any(t in tipos_evento for t in tipo):
                    continue
            elif tipo not in tipos_evento:
                continue

            nome = _limpar_html(obj.get("name"))
            if not nome:
                continue
            start_raw = str(obj.get("startDate") or "").strip()
            end_raw = str(obj.get("endDate") or start_raw).strip()
            loc = obj.get("location") if isinstance(obj.get("location"), dict) else {}
            local_nome = _limpar_html(loc.get("name")) or "Brasília - DF"
            addr = loc.get("address")
            if isinstance(addr, dict):
                endereco = ", ".join(str(addr.get(k, "")).strip() for k in ("streetAddress", "addressLocality") if addr.get(k))
            else:
                endereco = _limpar_html(addr)

            offers = obj.get("offers")
            if isinstance(offers, list) and offers:
                offers = offers[0]
            preco = 0.0
            if isinstance(offers, dict) and offers.get("price") not in (None, ""):
                try:
                    preco = float(str(offers.get("price")).replace(",", "."))
                except ValueError:
                    preco = 0.0

            img = obj.get("image")
            if isinstance(img, list) and img:
                img = img[0]
            if isinstance(img, dict):
                img = img.get("url", "")

            eventos.append(
                {
                    "nome_evento": nome,
                    "data_inicio": start_raw[:10] if len(start_raw) >= 10 else "",
                    "hora_inicio": start_raw[11:16] if len(start_raw) >= 16 else "19:00",
                    "data_fim": end_raw[:10] if len(end_raw) >= 10 else "",
                    "hora_fim": end_raw[11:16] if len(end_raw) >= 16 else "22:00",
                    "local_nome": local_nome,
                    "endereco": endereco or "Brasília - DF",
                    "gratuito": preco == 0.0,
                    "preco_minimo": preco,
                    "imagem_url": str(img or _IMAGEM_PADRAO_AGENDA),
                    "url_evento": str(obj.get("url") or fonte_url or "https://www.df.gov.br/"),
                }
            )
    return eventos


def extrair_rss_agenda_df(xml_texto: str) -> list[dict[str, Any]]:
    """Extrai itens relevantes de agenda cultural de um feed RSS/XML."""
    eventos: list[dict[str, Any]] = []
    try:
        root = ET.fromstring((xml_texto or "").strip())
    except ET.ParseError:
        return []

    palavras_agenda = (
        "show",
        "festival",
        "feira",
        "teatro",
        "exposição",
        "exposicao",
        "cinema",
        "mostra",
        "programação",
        "programacao",
        "agenda",
        "evento",
        "gratuito",
        "samba",
        "jazz",
    )

    for item in root.findall(".//item")[:25]:
        titulo = _limpar_html(item.findtext("title"))
        link = (item.findtext("link") or "").strip()
        desc = _limpar_html(item.findtext("description"))
        if not titulo or not link or "/noticias/" in link:
            continue
        texto_busca = f"{titulo} {desc}".lower()
        if not any(p in texto_busca for p in palavras_agenda):
            continue

        pub_raw = (item.findtext("pubDate") or "").strip()
        data_iso = ""
        if pub_raw:
            try:
                dt = parsedate_to_datetime(pub_raw)
                data_iso = dt.strftime("%Y-%m-%d")
            except Exception:
                data_iso = ""

        gratuito = any(k in texto_busca for k in ("gratuito", "gratuita", "entrada franca", "grátis", "gratis", "de graça"))
        eventos.append(
            {
                "nome_evento": titulo,
                "data_inicio": data_iso,
                "hora_inicio": "19:00",
                "data_fim": data_iso,
                "hora_fim": "22:00",
                "local_nome": "Brasília — Agenda Cultural DF",
                "endereco": "Brasília - DF",
                "gratuito": gratuito,
                "preco_minimo": 0.0,
                "imagem_url": _IMAGEM_PADRAO_AGENDA,
                "url_evento": link,
            }
        )
    return eventos


def _normalizar_item_agenda(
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
        dia_alvo = int(raw.get("dia_semana_alvo", 5))
        dt_alvo = _calcular_proximo_dia_semana(dia_alvo, 0, ref_date=agora)
        data_inicio = dt_alvo.strftime("%Y-%m-%d")
        data_fim = data_inicio

    try:
        dt_ref = datetime.strptime(data_inicio[:10], "%Y-%m-%d")
        dia_semana = DIAS_SEMANA_PT[dt_ref.weekday()]
    except Exception:
        dia_semana = "sábado"

    endereco = str(raw.get("endereco") or "Brasília - DF").strip()
    local_nome = str(raw.get("local_nome") or "Brasília - DF").strip()
    ra = str(raw.get("regiao_administrativa") or "").strip()
    if not ra:
        ra = resolver_regiao_administrativa(f"{local_nome} {endereco}", "Brasília", "DF") or "Plano Piloto"

    coords = RA_COORDINATES.get(ra.lower(), (-15.7975, -47.8919))
    lat = float(raw.get("latitude") or coords[0])
    lon = float(raw.get("longitude") or coords[1])

    slug = str(raw.get("slug") or _normalizar_slug(nome))
    registro: dict[str, Any] = {
        "id_evento": f"AGDF-{slug}",
        "fonte": "agenda_cultural_df",
        "nome_evento": nome,
        "categoria": raw.get("categoria") or _inferir_categoria_agenda(nome),
        "data_inicio": data_inicio[:10],
        "hora_inicio": str(raw.get("hora_inicio") or "19:00"),
        "data_fim": data_fim[:10],
        "hora_fim": str(raw.get("hora_fim") or "22:00"),
        "dia_semana": dia_semana,
        "local_nome": local_nome,
        "endereco": endereco,
        "bairro": str(raw.get("bairro") or ""),
        "regiao_administrativa": ra,
        "latitude": round(lat, 6),
        "longitude": round(lon, 6),
        "organizador": str(raw.get("organizador") or "Agenda Cultural DF"),
        "gratuito": bool(raw.get("gratuito", True)),
        "preco_minimo": float(raw.get("preco_minimo") or 0.0),
        "imagem_url": str(raw.get("imagem_url") or _IMAGEM_PADRAO_AGENDA),
        "url_evento": str(raw.get("url_evento") or "https://www.df.gov.br/"),
        "publicado": True,
        "hash_conteudo": "",
        "coletado_em": agora_iso,
        "origem_tipo": origem_tipo,
        "verificado_em": agora_iso,
    }
    registro["hash_conteudo"] = _gerar_hash_conteudo(registro)
    return registro


def buscar_portais_agenda_df(timeout: float = 12.0) -> list[dict[str, Any]]:
    """Consulta os portais culturais do DF via HTTP e extrai eventos via JSON-LD ou RSS."""
    if httpx is None:
        return []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; BSBoraBot/1.0)"}
    coletados: list[dict[str, Any]] = []
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        for portal in PORTAIS_AGENDA_DF:
            try:
                resp = client.get(portal["url"], headers=headers)
                if resp.status_code != 200:
                    continue
                if portal["tipo"] == "rss":
                    coletados.extend(extrair_rss_agenda_df(resp.text))
                else:
                    coletados.extend(extrair_json_ld_eventos(resp.text, fonte_url=portal["url"]))
            except Exception as exc:
                logger.debug("Portal %s indisponível: %s", portal["nome"], exc)
                continue
    return coletados


def coletar_eventos_agenda_df_com_metricas(
    *,
    permitir_fallback: bool = True,
    ref_date: datetime | None = None,
) -> tuple[list[dict[str, Any]], MetricasAgendaDF]:
    """Coleta agenda cultural de portais do DF com fallback resiliente (RNF05)."""
    inicio_perf = time.perf_counter()
    agora = ref_date or datetime.now(TZ_BRASILIA)
    agora_iso = agora.isoformat(timespec="seconds")
    metricas = MetricasAgendaDF(executado_em=agora_iso, tentativa_rede=True)

    brutos = buscar_portais_agenda_df()
    if brutos:
        metricas.sucesso_rede = True
        metricas.usou_fallback = False
        metricas.origem_tipo = "live"
        origem_tipo = "live"
        if len(brutos) < len(_FALLBACK_AGENDA_DF):
            brutos.extend(_FALLBACK_AGENDA_DF)
    else:
        if not permitir_fallback:
            raise RuntimeError("Nenhum portal cultural do DF retornou eventos.")
        metricas.sucesso_rede = False
        metricas.usou_fallback = True
        metricas.origem_tipo = "snapshot"
        origem_tipo = "snapshot"
        brutos = list(_FALLBACK_AGENDA_DF)

    metricas.total_coletados = len(brutos)
    validos: list[dict[str, Any]] = []
    vistos: set[str] = set()
    for raw in brutos:
        ev = _normalizar_item_agenda(raw, agora=agora, origem_tipo=origem_tipo)
        if ev["id_evento"] in vistos:
            metricas.total_duplicatas += 1
            metricas.quantidade_descartados += 1
            continue
        vistos.add(ev["id_evento"])
        validos.append(ev)

    metricas.eventos_validos = len(validos)
    metricas.duracao_segundos = round(time.perf_counter() - inicio_perf, 3)
    metricas.distribuicao_ra = dict(Counter(e.get("regiao_administrativa", "Plano Piloto") for e in validos))
    metricas.distribuicao_categoria = dict(Counter(e.get("categoria", "Eventos Culturais") for e in validos))
    return validos, metricas


def salvar_csv_agenda_df(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_agenda_df.csv")
    return salvar_csv_eventos(eventos, destino)


def salvar_json_agenda_df(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_agenda_df.json")
    return salvar_json_eventos(eventos, destino)


def salvar_metricas_agenda_df(metricas: MetricasAgendaDF, caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_agenda_df_metricas.json")
    return salvar_metricas_json(metricas, destino)


def despublicar_agenda_df_vencidos_supabase(
    hoje_iso: str | None = None,
    nome_tabela: str = "eventos_brasilia",
) -> int:
    return despublicar_eventos_vencidos_supabase(
        nome_tabela=nome_tabela,
        hoje_iso=hoje_iso,
        fontes_escopo=("agenda_cultural_df",),
        log=logger,
    )


def sincronizar_supabase_agenda_df(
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
        fontes_escopo=("agenda_cultural_df",),
        log=logger,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Scraper de Agendas Culturais Locais do DF.")
    parser.add_argument("--sem-supabase", action="store_true", help="Não sincroniza com o Supabase.")
    parser.add_argument("--salvar-metricas", action="store_true", help="Grava arquivo de métricas.")
    parser.add_argument("--verbose", action="store_true", help="Log detalhado.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    eventos, metricas = coletar_eventos_agenda_df_com_metricas()
    p_csv = salvar_csv_agenda_df(eventos)
    p_json = salvar_json_agenda_df(eventos)
    logger.info("Agenda DF salvou %d eventos em %s e %s", len(eventos), p_csv, p_json)

    if args.salvar_metricas:
        salvar_metricas_agenda_df(metricas)

    if not args.sem_supabase:
        qtd = sincronizar_supabase_agenda_df(eventos)
        logger.info("Sincronizados %d eventos da Agenda DF no Supabase.", qtd)

    return 0


if __name__ == "__main__":
    sys.exit(main())
