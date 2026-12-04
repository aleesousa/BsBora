"""Adaptador de eventos da agenda cultural e entretenimento de Brasília (Sympla, Geek, CCBB).

Conecta o Agente de Eventos (BSBora) à tabela de eventos no Supabase e a snapshots
locais verificados em disco (resiliência RNF05).
"""

from dataclasses import replace
from datetime import date, datetime, time
from decimal import Decimal
import json
import logging
from pathlib import Path
import re
from typing import Annotated, Any
import uuid
from zoneinfo import ZoneInfo

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .cinema import CinemaSession, load_cinema
from .config import ROOT, Settings
from .contracts import CinemaTour, EventTour, Tour, today_local, validar_coordenadas_df, validar_url_http
from .errors import AssistantError
from .events_reconciler import (
    CatalogItem,
    DadosCartaz,
    DetalheDivergencia,
    ResultadoConciliacao,
    StatusConciliacao,
    conciliar_evento_cartaz,
    parse_horario_sessao,
    parse_preco_reais,
)

logger = logging.getLogger("bsbora.events_adapter")
TZ_BRASILIA = ZoneInfo("America/Sao_Paulo")

CINEMA_REGIONS: dict[str, list[str]] = {
    "Cine Araújo Lago Sul": ["Lago Sul"],
    "Cine Brasilia": ["Plano Piloto"],
    "Cine Brasília": ["Plano Piloto"],
    "Cine Cultura Liberty Mall": ["Plano Piloto"],
    "Cine Drive-in": ["Plano Piloto"],
    "Cine Drive-In": ["Plano Piloto"],
    "Cine Drive-in de Brasília": ["Plano Piloto"],
    "Cine Drive-In de Brasília": ["Plano Piloto"],
    "Cineflix JK Shopping (Brasília)": ["Taguatinga", "Ceilândia"],
    "Cinemark Iguatemi Brasília": ["Lago Norte"],
    "Cinemark Pier 21": ["Lago Sul", "Plano Piloto"],
    "Cinemark Taguatinga": ["Taguatinga", "Águas Claras"],
    "Cinesystem Caixa Brasília": ["Guará"],
    "Kinoplex Boulevard": ["Plano Piloto"],
    "Kinoplex ParkShopping": ["Guará"],
    "Kinoplex Pátio Brasil": ["Plano Piloto"],
}


def get_cinema_regions(cinema_nome: str | None, endereco: str | None = None) -> list[str]:
    """Determina a(s) Região(ões) Administrativa(s) de um cinema do DF."""
    name = (cinema_nome or "").strip()
    if name in CINEMA_REGIONS:
        return CINEMA_REGIONS[name]

    for key, regions in CINEMA_REGIONS.items():
        if key.lower() in name.lower() or name.lower() in key.lower():
            return regions

    text = f"{name} {endereco or ''}"
    found = []
    if re.search(r"Asa Sul|Asa Norte|Setor Comercial|Plano Piloto", text, re.I):
        found.append("Plano Piloto")
    if re.search(r"Guará|Guara", text, re.I):
        found.append("Guará")
    if re.search(r"Taguatinga|Areal", text, re.I):
        found.append("Taguatinga")
    if re.search(r"Lago Sul", text, re.I):
        found.append("Lago Sul")
    if re.search(r"Lago Norte", text, re.I):
        found.append("Lago Norte")
    if re.search(r"Ceilândia|Ceilandia", text, re.I):
        found.append("Ceilândia")
    if re.search(r"Águas Claras|Aguas Claras", text, re.I):
        found.append("Águas Claras")

    return found if found else ["Não informada"]


class EventRecord(BaseModel):
    """Representa um registro bruto da tabela eventos_sympla / eventos_brasilia."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    id_evento: Annotated[str, Field(min_length=1, max_length=120)]
    fonte: str = "sympla"
    nome_evento: Annotated[str, Field(min_length=1, max_length=300)]
    categoria: str | None = None
    data_inicio: date | None = None
    hora_inicio: time | None = None
    data_fim: date | None = None
    hora_fim: time | None = None
    dia_semana: str | None = None
    local_nome: str | None = None
    endereco: str | None = None
    bairro: str | None = None
    regiao_administrativa: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    organizador: str | None = None
    gratuito: bool = False
    preco_minimo: Annotated[Decimal, Field(ge=0, allow_inf_nan=False)] | None = None
    imagem_url: str | None = None
    url_evento: str | None = None
    publicado: bool = True
    coletado_em: datetime | None = None

    @field_validator("url_evento", "imagem_url", mode="before")
    @classmethod
    def _sanitizar_urls(cls, v: Any) -> str | None:
        return validar_url_http(v)

    def as_tour(self, origem_tabela: str = "eventos_sympla") -> EventTour:
        partes_desc = []
        if self.local_nome:
            partes_desc.append(self.local_nome)
        if self.bairro and self.bairro.lower() != (self.regiao_administrativa or "").lower():
            partes_desc.append(self.bairro)
        if self.organizador:
            partes_desc.append(f"Organização: {self.organizador}")
        if self.fonte:
            partes_desc.append(f"Fonte: {self.fonte}")
        descricao = " · ".join(partes_desc) or "Evento cultural em Brasília."

        # Regras de preço determinísticas (E-05 e E-08)
        if self.gratuito:
            regras = "Entrada franca / gratuito confirmado."
            preco_min = Decimal("0.00")
            preco_max = Decimal("0.00")
        elif self.preco_minimo is not None:
            regras = f"A partir de R$ {self.preco_minimo:.2f} (conferir taxa e lotes na fonte oficial)."
            preco_min = self.preco_minimo
            # O menor lote não confirma o valor aplicável nem um teto de gasto.
            preco_max = None
        else:
            regras = "Valor sob consulta / não informado pela organização."
            preco_min = None
            preco_max = None

        data_str = self.data_inicio.strftime("%d/%m/%Y") if self.data_inicio else ""
        hora_str = self.hora_inicio.strftime("%H:%M") if self.hora_inicio else ""
        if data_str and hora_str:
            horarios = f"{data_str} às {hora_str}"
        elif data_str:
            horarios = f"A partir de {data_str}"
        else:
            horarios = "Horário sob consulta"

        texto_loc = f"{self.local_nome or ''} {self.endereco or ''} {self.categoria or ''} {self.nome_evento or ''}".lower()
        if any(k in texto_loc for k in ["corrida", "maratona", "trail run", "eixao", "eixão", "trilha", "caminhada ecologica", "caminhada ecológica", "canoa", "sup", "remada", "deck", "agua mineral", "água mineral", "cachoeira", "poço azul", "poco azul", "chapada imperial", "salto do tororó", "salto do tororo"]):
            ambiente = "ao_ar_livre"
        elif any(k in texto_loc for k in ["feira da torre", "torre de tv", "quituart", "troca da bandeira", "praça dos três poderes", "nicolândia", "nicolandia", "fazendinha", "zoológico", "zoologico", "prainha", "garças", "garcas"]):
            ambiente = "ao_ar_livre"
        elif any(k in texto_loc for k in ["ccbb", "teatro", "luderia", "shopping", "cinema", "galeria", "museu", "caixa cultural", "renato russo", "cine brasilia", "conic", "infinu", "feira do guara", "feira do guará", "feira central de ceilandia", "feira central de ceilândia", "mercadao", "mercadão", "clube do choro", "ulysses", "arena - mané garrincha", "arena brb", "itamaraty", "congresso", "memorial jk", "panteão", "panteao", "planetário", "planetario", "sesi lab", "correios"]):
            ambiente = "coberto"
        elif any(k in texto_loc for k in ["parque", "ar livre", "ao ar livre", "orla", "estacionamento", "esplanada", "lago paranoa", "lago paranoá", "jardim botanico", "jardim botânico", "ermida", "praca", "praça", "zoologico", "zoológico", "flona"]):
            ambiente = "ao_ar_livre"
        else:
            ambiente = "coberto"

        # Classificação para crianças / famílias
        if self.fonte == "infantil_familia" or any(k in texto_loc for k in ["infantil", "criança", "crianca", "família", "familia", "planetário", "planetario", "zoológico", "zoologico", "nicolândia", "nicolandia", "fazendinha", "sesi lab", "gente arteira", "bonecos"]):
            adequado_criancas = True
        elif any(k in texto_loc for k in ["balada", "open bar", "funk", "rave", "18+", "maiores de 18", "proibido menores"]):
            adequado_criancas = False
        else:
            adequado_criancas = None

        verificado = self.coletado_em.date() if self.coletado_em else today_local()
        lat, lon = validar_coordenadas_df(self.latitude, self.longitude)

        return EventTour(
            codigo=self.id_evento if origem_tabela == "locais_osm" or self.id_evento.startswith("OSM-") else f"EVT-{self.id_evento}",
            nome=self.nome_evento,
            descricao=descricao,
            categoria=self.categoria or "Eventos",
            regiao_administrativa=self.regiao_administrativa or "Não informada",
            endereco=self.endereco,
            ambiente=ambiente,
            adequado_criancas=adequado_criancas,
            acessibilidade=None,
            horarios=horarios,
            preco_minimo=preco_min,
            preco_maximo=preco_max,
            regras_preco=regras,
            fonte_url=self.url_evento or "https://www.sympla.com.br",
            verificado_em=verificado,
            publicado=self.publicado,
            origem_tabela=origem_tabela,
            fonte=self.fonte,
            data_inicio=self.data_inicio,
            hora_inicio=self.hora_inicio,
            data_fim=self.data_fim,
            hora_fim=self.hora_fim,
            dia_semana=self.dia_semana,
            local_nome=self.local_nome,
            organizador=self.organizador,
            gratuito=self.gratuito,
            imagem_url=self.imagem_url,
            url_evento=self.url_evento,
            latitude=lat,
            longitude=lon,
        )


def _anotar_fonte(fontes: dict[str, str] | None, parte: str, origem: str) -> None:
    """Informa de onde veio cada parte do catálogo, quando quem chamou pediu (parâmetro `fontes`).

    Origens: supabase, arquivo_local (Supabase não configurado para a parte),
    arquivo_local_apos_falha (Supabase falhou e o snapshot local foi usado), falhou, vazio, demo.
    """
    if fontes is not None:
        fontes[parte] = origem


async def load_events(settings: Settings, client: httpx.AsyncClient | None = None, *,
                      fontes: dict[str, str] | None = None) -> list[EventTour]:
    """Carrega eventos publicados com resiliência: Supabase ou fallback offline (RNF05).

    Com `fontes`, registra em fontes["eventos"] de onde os eventos vieram.
    """
    tours: list[EventTour] = []
    seen: set[str] = set()
    hoje = today_local()
    supabase_falhou = False

    # 1. Tentativa de carregamento via Supabase REST API (se configurado)
    if settings.catalog_source == "supabase" and settings.catalog_configured and client is not None:
        tabelas_candidatas = [t for t in settings.enabled_tables if t in ("eventos_brasilia", "eventos_sympla", "locais_osm")]
        for tabela in tabelas_candidatas:
            offset = 0
            try:
                while True:
                    resp = await client.get(
                        f"{settings.supabase_url}/rest/v1/{tabela}",
                        params={
                            "select": "*",
                            "publicado": "eq.true",
                            "order": "data_inicio.asc,hora_inicio.asc,id_evento.asc",
                            "limit": 500,
                            "offset": offset,
                        },
                        headers={"apikey": settings.supabase_publishable_key},
                        timeout=12,
                    )
                    if resp.is_success:
                        page = resp.json()
                        if not isinstance(page, list) or not page:
                            break
                        for row in page:
                            try:
                                rec = EventRecord.model_validate(row)
                                if rec.id_evento in seen:
                                    continue
                                seen.add(rec.id_evento)
                                if rec.publicado:
                                    tour = rec.as_tour(origem_tabela=tabela)
                                    if tour.upcoming:
                                        tours.append(tour)
                            except ValidationError:
                                continue
                        offset += len(page)
                        if len(page) < 500:
                            break
                    else:
                        supabase_falhou = True
                        break
            except Exception as exc:
                supabase_falhou = True
                logger.debug("Tentativa Supabase na tabela %s falhou: %s", tabela, exc)
        if tours:
            _anotar_fonte(fontes, "eventos", "supabase")
            return tours

    # 2. Fallback offline local em JSON (RNF05)
    caminhos_locais = [
        ROOT / "dados" / "scraper" / "eventos_consolidados_brasilia.json",
        ROOT / "dados" / "scraper" / "eventos_brasilia.json",
    ]
    origem_local = next((t for t in settings.enabled_tables if t in ("eventos_sympla", "eventos_brasilia")), "eventos_sympla")
    for caminho in caminhos_locais:
        if caminho.is_file():
            try:
                dados = json.loads(caminho.read_text(encoding="utf-8"))
                if isinstance(dados, list):
                    for row in dados:
                        try:
                            rec = EventRecord.model_validate(row)
                            if rec.id_evento in seen:
                                continue
                            seen.add(rec.id_evento)
                            if rec.publicado:
                                tour = rec.as_tour(origem_tabela=origem_local)
                                if tour.upcoming:
                                    tours.append(tour)
                        except ValidationError:
                            continue
                    if tours:
                        _anotar_fonte(fontes, "eventos", "arquivo_local_apos_falha" if supabase_falhou else "arquivo_local")
                        return tours
            except Exception:
                continue

    _anotar_fonte(fontes, "eventos", "falhou" if supabase_falhou else "vazio")
    return tours


async def load_cinema_reconciliation(
    settings: Settings,
    client: httpx.AsyncClient | None = None,
    *,
    fontes: dict[str, str] | None = None,
) -> list[CinemaTour]:
    """Carrega sessões de cinema do Supabase ou snapshot local (RNF05) enriquecendo a RA do cinema.

    Com `fontes`, registra em fontes["cinema"] de onde as sessões vieram.
    """
    cinema_tours: list[CinemaTour] = []
    seen_codigos: set[str] = set()
    hoje = today_local()
    supabase_falhou = False

    def _enrich_cinema(tour: CinemaTour) -> CinemaTour:
        if tour.regiao_administrativa == "Não informada":
            ra_list = get_cinema_regions(tour.cinema_nome, tour.endereco)
            if ra_list and ra_list[0] != "Não informada":
                return tour.model_copy(update={"regiao_administrativa": ra_list[0]})
        return tour

    if (
        settings.catalog_source == "supabase"
        and settings.catalog_configured
        and client is not None
        and "sessoes_cinema" in settings.enabled_tables
    ):
        try:
            for tour in await load_cinema(settings, client):
                if tour.codigo not in seen_codigos:
                    seen_codigos.add(tour.codigo)
                    cinema_tours.append(_enrich_cinema(tour))
            if cinema_tours:
                _anotar_fonte(fontes, "cinema", "supabase")
                return cinema_tours
        except Exception as exc:
            supabase_falhou = True
            logger.debug("Consulta Supabase sessoes_cinema falhou na conciliação: %s", exc)

    caminho_cinema = ROOT / "dados" / "scraper" / "sessoes_brasilia.json"
    if caminho_cinema.is_file():
        try:
            dados = json.loads(caminho_cinema.read_text(encoding="utf-8"))
            if isinstance(dados, list):
                for row in dados:
                    if not isinstance(row, dict):
                        continue
                    try:
                        row_norm = dict(row)
                        if "id" not in row_norm:
                            chave = "|".join(
                                str(row_norm.get(k, ""))
                                for k in ("cinema_nome", "filme", "data", "horario", "sala")
                            )
                            row_norm["id"] = str(uuid.uuid5(uuid.NAMESPACE_URL, chave))
                        dur_raw = row_norm.get("duracao_min")
                        if isinstance(dur_raw, str):
                            row_norm["duracao_min"] = int(dur_raw.strip()) if dur_raw.strip().isdigit() else None
                        session = CinemaSession.model_validate(row_norm)
                        if session.publicado and session.data >= hoje:
                            tour = session.as_tour()
                            if tour.upcoming and tour.codigo not in seen_codigos:
                                seen_codigos.add(tour.codigo)
                                cinema_tours.append(_enrich_cinema(tour))
                    except (ValidationError, ValueError):
                        continue
        except Exception as exc:
            logger.debug("Falha ao ler snapshot local de cinemas: %s", exc)

    if cinema_tours:
        _anotar_fonte(fontes, "cinema", "arquivo_local_apos_falha" if supabase_falhou else "arquivo_local")
    else:
        _anotar_fonte(fontes, "cinema", "falhou" if supabase_falhou else "vazio")
    return cinema_tours


async def load_reconciliation_catalog(
    settings: Settings,
    client: httpx.AsyncClient | None = None,
    *,
    events: list[EventTour] | None = None,
    include_cinema: bool = True,
    include_catalog: bool = True,
    fontes: dict[str, str] | None = None,
) -> list[CatalogItem]:
    """Reúne eventos, sessões de cinema e passeios permanentes para conciliação multimodal.

    Com `fontes`, registra a origem de cada parte (eventos, cinema e passeios); sem ele,
    o comportamento é o mesmo de antes.
    """
    catalogo: list[CatalogItem] = []
    seen_codigos: set[str] = set()

    eventos = list(events) if events is not None else await load_events(settings, client=client, fontes=fontes)
    for ev in eventos:
        if ev.codigo not in seen_codigos:
            seen_codigos.add(ev.codigo)
            catalogo.append(ev)

    if include_cinema:
        for cin in await load_cinema_reconciliation(settings, client=client, fontes=fontes):
            if cin.codigo not in seen_codigos:
                seen_codigos.add(cin.codigo)
                catalogo.append(cin)

    if include_catalog:
        if settings.catalog_source == "supabase" and settings.catalog_configured and client is not None:
            from .catalog import load_catalog

            _anotar_fonte(fontes, "passeios", "nao_configurado")
            for tabela in settings.enabled_tables:
                if tabela in ("passeios", "passeios_catalogo"):
                    try:
                        fonte = replace(settings, catalog_table=tabela, catalog_tables=())
                        for tour in await load_catalog(fonte, client, all_records=True):
                            if tour.codigo not in seen_codigos:
                                seen_codigos.add(tour.codigo)
                                catalogo.append(tour)
                        _anotar_fonte(fontes, "passeios", "supabase")
                    except Exception as exc:
                        _anotar_fonte(fontes, "passeios", "falhou")
                        logger.debug("Falha ao carregar %s para conciliação: %s", tabela, exc)
        elif settings.catalog_source == "demo":
            _anotar_fonte(fontes, "passeios", "demo")
            demo_path = ROOT / "web" / "dist" / "catalogo-demo.json"
            if demo_path.is_file():
                try:
                    dados = json.loads(demo_path.read_text(encoding="utf-8"))
                    if isinstance(dados, list):
                        for row in dados:
                            try:
                                tour = Tour.model_validate(row)
                                if tour.codigo not in seen_codigos:
                                    seen_codigos.add(tour.codigo)
                                    catalogo.append(tour)
                            except ValidationError:
                                continue
                except Exception as exc:
                    logger.debug("Falha ao ler catalogo-demo.json para conciliação: %s", exc)

    return catalogo


async def reconcile_poster_event(
    dados_cartaz: DadosCartaz | dict[str, Any],
    settings: Settings,
    client: httpx.AsyncClient | None = None,
    *,
    catalogo: list[CatalogItem] | None = None,
) -> ResultadoConciliacao:
    """Carrega o catálogo unificado (eventos, cinemas e passeios) e concilia o cartaz (Semana 5)."""
    itens_catalogo = catalogo if catalogo is not None else await load_reconciliation_catalog(settings, client=client)
    return conciliar_evento_cartaz(dados_cartaz, catalogo=itens_catalogo)


