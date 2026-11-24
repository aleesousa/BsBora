"""Adaptador de eventos da agenda cultural e entretenimento de Brasília (Sympla, Geek, CCBB).

Conecta o Agente de Eventos (BSBora) à tabela de eventos no Supabase e a snapshots
locais verificados em disco (resiliência RNF05).
"""

from datetime import date, datetime, time
from decimal import Decimal
import json
import logging
from pathlib import Path
from typing import Annotated
from zoneinfo import ZoneInfo

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .config import ROOT, Settings
from .contracts import EventTour, today_local
from .errors import AssistantError
from .events_reconciler import (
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
    regiao_administrativa: str = "Plano Piloto"
    latitude: float | None = None
    longitude: float | None = None
    organizador: str | None = None
    gratuito: bool = False
    preco_minimo: Annotated[Decimal, Field(ge=0, allow_inf_nan=False)] | None = None
    imagem_url: str | None = None
    url_evento: str | None = None
    publicado: bool = True
    coletado_em: datetime | None = None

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

        return EventTour(
            codigo=f"EVT-{self.id_evento}",
            nome=self.nome_evento,
            descricao=descricao,
            categoria=self.categoria or "Eventos",
            regiao_administrativa=self.regiao_administrativa or "Plano Piloto",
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
        )


async def load_events(settings: Settings, client: httpx.AsyncClient | None = None) -> list[EventTour]:
    """Carrega eventos publicados com resiliência: Supabase ou fallback offline (RNF05)."""
    tours: list[EventTour] = []
    seen: set[str] = set()
    hoje = today_local()

    # 1. Tentativa de carregamento via Supabase REST API (se configurado)
    if settings.catalog_source == "supabase" and settings.catalog_configured and client is not None:
        tabelas_candidatas = [t for t in settings.enabled_tables if t in ("eventos_brasilia", "eventos_sympla")]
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
                    if resp.status_code == 200:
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
                        break
            except Exception as exc:
                logger.debug("Tentativa Supabase na tabela %s falhou: %s", tabela, exc)
        if tours:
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
                        return tours
            except Exception:
                continue

    return tours


async def reconcile_poster_event(
    dados_cartaz: DadosCartaz | dict[str, Any],
    settings: Settings,
    client: httpx.AsyncClient | None = None,
) -> ResultadoConciliacao:
    """Carrega o catálogo e executa a conciliação do evento extraído do cartaz (Semana 5)."""
    catalogo = await load_events(settings, client=client)
    return conciliar_evento_cartaz(dados_cartaz, catalogo=catalogo)


