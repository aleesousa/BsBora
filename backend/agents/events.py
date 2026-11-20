"""Agente de Eventos e Entretenimento (Semana 4 — BSBora).

Responsabilidade Principal:
- Consultar o catálogo de lazer e eventos no Supabase (RAG semântico + consultas estruturadas de cinema).
- Aplicar filtros determinísticos de restrição (público-alvo, crianças, acessibilidade, região, preço, data).
- Retornar os passeios e sessões candidatos com suas respectivas fontes e metadados completos.
"""

from dataclasses import replace
from datetime import date
from decimal import Decimal
import re
import unicodedata

import httpx

from ..catalog import load_catalog
from ..cinema import load_cinema
from ..config import Settings
from ..contracts import CinemaTour, EventTour, SearchRequest, Tour, parse_tour
from ..events_adapter import load_events
from ..retrieval import search
from .contracts import EventCandidate, EventsFilter, EventsResponse
from .weather import RA_COORDINATES, get_weather_forecast, normalize_ra_name

# Mapeamento de cinemas do DF para suas respectivas Regiões Administrativas (RAs)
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


def normalize_text(value: str | None) -> str:
    """Remove acentos, converte para minúsculas e remove espaços extras."""
    if not value:
        return ""
    normalized = unicodedata.normalize("NFKD", value.casefold().strip())
    return "".join(c for c in normalized if not unicodedata.combining(c))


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


def extract_mentioned_ra(text: str | None) -> str | None:
    """Extrai o nome de uma das 37 RAs do DF mencionadas no texto."""
    if not text:
        return None
    norm = normalize_text(text)
    for ra in sorted(RA_COORDINATES.keys(), key=len, reverse=True):
        if re.search(rf"\b{re.escape(ra)}\b", norm):
            return ra.title()
    return None


class EventsAgent:
    """Agente especialista em eventos, cinema e lazer do BSBora."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings.from_env()

    async def discover(self, filters: EventsFilter, client: httpx.AsyncClient | None = None, *,
                       ranking_codigos: list[str] | None = None) -> EventsResponse:
        """Busca passeios e sessões no catálogo aplicando os filtros determinísticos solicitados."""
        if client is None:
            async with httpx.AsyncClient(trust_env=False) as auto_client:
                return await self.discover(filters, auto_client, ranking_codigos=ranking_codigos)

        all_tours: list[Tour] = []
        warnings: list[str] = []

        # 1. Recuperação: Se houver busca semântica em linguagem natural e Supabase configurado
        if filters.query and self.settings.catalog_source == "supabase" and self.settings.catalog_configured:
            try:
                search_req = SearchRequest(
                    message=filters.query,
                    preferred_dates=[filters.data_desejada] if filters.data_desejada else [],
                )
                search_res = await search(search_req, self.settings, client)
                # Extrai os metadados dos matches retornados preservando discriminadores de Tour/Cinema/Evento
                for match in search_res.matches:
                    all_tours.append(parse_tour(match.metadata))
            except Exception as exc:
                warnings.append(f"A busca semântica não pôde ser completada: {exc}. Usando catálogo direto.")

        # 2. Se não houver tours recuperados por semântica (ou se for consulta direta/demo), carrega do catálogo
        if not all_tours:
            try:
                # Carrega passeios padrão
                tours = await load_catalog(self.settings, client)
                all_tours.extend(tours)

                # Se a busca envolve entretenimento ou cinema, inclui sessões de cinema se configurado
                norm_cats = [normalize_text(c) for c in filters.categorias if c]
                if (
                    self.settings.catalog_source == "supabase"
                    and "sessoes_cinema" in self.settings.enabled_tables
                    and (not filters.categorias or "entretenimento" in norm_cats)
                ):
                    cinema_settings = replace(self.settings, catalog_table="sessoes_cinema", catalog_tables=())
                    cinema_tours = await load_cinema(cinema_settings, client)
                    all_tours.extend(cinema_tours)

                # Se busca envolve agenda cultural, entretenimento ou geek, carrega eventos se habilitado (E-02 e E-08)
                tabelas_eventos = {"eventos_sympla", "eventos_brasilia"}
                tem_fonte_eventos = bool(tabelas_eventos & set(self.settings.enabled_tables))
                if tem_fonte_eventos and self.settings.catalog_table not in tabelas_eventos:
                    try:
                        event_tours = await load_events(self.settings, client)
                        all_tours.extend(event_tours)
                    except Exception as exc:
                        warnings.append(f"Aviso ao consultar agenda de eventos: {exc}")
            except Exception as exc:
                return EventsResponse(
                    execution_id=filters.execution_id,
                    situacao="erro",
                    status="error",
                    total_encontrados=0,
                    candidatos=[],
                    filtros_aplicados=filters,
                    mensagens_aviso=[f"Erro ao consultar catálogo: {exc}"],
                )

        # 3. Converter para candidatos e enriquecer regiões de cinema e eventos
        candidates: list[EventCandidate] = []
        for tour in all_tours:
            if self.settings.catalog_source != "demo" and not tour.publicado:
                continue

            tipo = (
                "cinema"
                if isinstance(tour, CinemaTour) or getattr(tour, "origem_tabela", "") == "sessoes_cinema"
                else "evento"
                if isinstance(tour, EventTour) or getattr(tour, "origem_tabela", "") in ("eventos_sympla", "eventos_brasilia")
                else "passeio"
            )
            regiao = tour.regiao_administrativa

            cinema_nome = getattr(tour, "cinema_nome", None)
            sessao_data = getattr(tour, "sessao_data", None)
            sessao_horario = getattr(tour, "sessao_horario", None)
            data_inicio = getattr(tour, "data_inicio", None)
            data_fim = getattr(tour, "data_fim", None)
            fonte = getattr(tour, "fonte", None)

            if tipo == "cinema":
                regions = get_cinema_regions(cinema_nome, tour.endereco)
                if regiao == "Não informada" and regions:
                    regiao = regions[0]

            preco_min_cents = int(round(tour.preco_minimo * 100)) if tour.preco_minimo is not None else None
            preco_max_cents = int(round(tour.preco_maximo * 100)) if tour.preco_maximo is not None else None

            candidate = EventCandidate(
                codigo=tour.codigo,
                nome=tour.nome,
                descricao=tour.descricao,
                categoria=tour.categoria,
                regiao_administrativa=regiao,
                endereco=tour.endereco,
                horarios=tour.horarios,
                preco_minimo=tour.preco_minimo,
                preco_maximo=tour.preco_maximo,
                preco_minimo_centavos=preco_min_cents,
                preco_maximo_centavos=preco_max_cents,
                custo_base_tipo="por_pessoa",
                regras_preco=tour.regras_preco,
                ambiente=tour.ambiente,
                adequado_criancas=tour.adequado_criancas,
                acessibilidade=tour.acessibilidade,
                duracao_estimada_minutos=tour.duracao_estimada_minutos,
                fonte_url=tour.fonte_url,
                verificado_em=tour.verificado_em,
                tipo=tipo,
                sessao_data=sessao_data,
                sessao_horario=sessao_horario,
                cinema_nome=cinema_nome,
                data_inicio=data_inicio,
                data_fim=data_fim,
                fonte=fonte,
            )
            candidates.append(candidate)

        # 4. Aplicação de filtros determinísticos
        filtered = self._apply_filters(candidates, filters, warnings)

        # 5. Consulta da ferramenta de Clima (Open-Meteo) para a RA e data do passeio
        weather_info = None
        if filters.data_desejada and filters.checar_clima:
            regiao_alvo = filters.regiao
            if not regiao_alvo or regiao_alvo == "Não informada":
                if filters.query:
                    ra_query = extract_mentioned_ra(filters.query)
                    if ra_query:
                        regiao_alvo = ra_query
                if not regiao_alvo or regiao_alvo == "Não informada":
                    ras_candidatos = [
                        c.regiao_administrativa
                        for c in filtered
                        if c.regiao_administrativa and c.regiao_administrativa != "Não informada"
                    ]
                    if ras_candidatos:
                        from collections import Counter

                        regiao_alvo = Counter(ras_candidatos).most_common(1)[0][0]

            weather_info = await get_weather_forecast(regiao_alvo, filters.data_desejada, client)
            if weather_info.aviso:
                warnings.append(weather_info.aviso)
            if weather_info.chove:
                norm_filt_amb = normalize_text(filters.ambiente) if filters.ambiente else ""
                if norm_filt_amb in ("aberto", "ao_ar_livre", "ar_livre"):
                    warnings.append(
                        f"Alerta de Clima Desfavorável: Você solicitou opções ao ar livre, mas há previsão de chuva "
                        f"({weather_info.probabilidade_chuva or 0}%) em {weather_info.regiao} para {filters.data_desejada.strftime('%d/%m/%Y')}. "
                        f"Recomendamos avaliar alternativas cobertas (cinemas, teatros e museus)."
                    )

        # 6. Ordenação e limitação (combina prioridade por clima e ranking de relevância do RAG)
        chove_e_sem_filtro_aberto = (
            weather_info is not None
            and weather_info.chove
            and normalize_text(filters.ambiente or "") not in ("aberto", "ao_ar_livre", "ar_livre")
        )
        posicoes = {codigo: i for i, codigo in enumerate(ranking_codigos or [])}
        filtered.sort(
            key=lambda c: (
                0 if not chove_e_sem_filtro_aberto or c.ambiente == "coberto" or c.tipo == "cinema" else 1,
                posicoes.get(c.codigo, len(posicoes)),
            )
        )
        filtered = filtered[: filters.limite]

        status = "ok" if filtered else "no_match"
        situacao = "ok" if filtered else "dados_insuficientes"
        if not filtered and not warnings:
            warnings.append("Nenhum passeio ou evento atendeu a todos os filtros informados.")

        return EventsResponse(
            execution_id=filters.execution_id,
            situacao=situacao,
            status=status,
            total_encontrados=len(filtered),
            candidatos=filtered,
            previsao_clima=weather_info,
            filtros_aplicados=filters,
            mensagens_aviso=warnings,
        )

    def _apply_filters(
        self,
        candidates: list[EventCandidate],
        filters: EventsFilter,
        warnings: list[str],
    ) -> list[EventCandidate]:
        result = []
        excluded_for_children_unverified = 0

        norm_filter_region = normalize_text(filters.regiao)
        norm_filter_categories = [normalize_text(c) for c in filters.categorias if c]
        norm_access = normalize_text(filters.acessibilidade)
        excluded_codes = set(filters.exclude_codigos)

        for item in candidates:
            # Exclusão de códigos anteriores (apoio à substituição e revisão por orçamento)
            if item.codigo in excluded_codes:
                continue

            # Filtro por Região Administrativa
            if norm_filter_region:
                item_region = normalize_text(item.regiao_administrativa)
                cinema_regions = [normalize_text(r) for r in get_cinema_regions(item.cinema_nome, item.endereco)] if item.tipo == "cinema" else []
                if norm_filter_region != item_region and norm_filter_region not in cinema_regions:
                    continue

            # Filtro por Categorias
            if norm_filter_categories:
                item_cat = normalize_text(item.categoria)
                if item_cat not in norm_filter_categories:
                    continue

            # Filtro por Crianças (RF14/RF42/RNF02: estritamente True, sem deduções)
            if filters.criancas is True:
                if item.adequado_criancas is not True:
                    if item.adequado_criancas is None:
                        excluded_for_children_unverified += 1
                    continue

            # Filtro por Acessibilidade (E-04: confirmação positiva estrita, rejeita negações)
            if norm_access:
                item_access = normalize_text(item.acessibilidade)
                if not item_access:
                    continue
                if re.search(rf"\b(nao|sem)\s+(possui\s+)?{re.escape(norm_access)}\b", item_access):
                    continue
                if norm_access not in item_access:
                    continue

            # Filtro por Ambiente (E-03: mapeia aberto para ao_ar_livre; misto não vira coberto)
            if filters.ambiente:
                norm_item_amb = normalize_text(item.ambiente)
                norm_filt_amb = normalize_text(filters.ambiente)
                if norm_filt_amb in ("aberto", "ao_ar_livre", "ar_livre"):
                    if norm_item_amb not in ("aberto", "ao_ar_livre", "ar_livre"):
                        continue
                elif norm_filt_amb == "coberto":
                    if norm_item_amb != "coberto" and item.tipo != "cinema":
                        continue
                else:
                    if norm_item_amb != norm_filt_amb:
                        continue

            # Filtro por Preço Máximo por pessoa (E-05: teto zero exige gratuidade confirmada)
            if filters.preco_maximo is not None:
                if filters.preco_maximo == Decimal("0.00"):
                    # Preço confirmado maior que zero descarta
                    if item.preco_minimo is not None and item.preco_minimo > Decimal("0.00"):
                        continue
                elif item.preco_minimo is not None and item.preco_minimo > filters.preco_maximo:
                    continue

            # Filtro por Público-Alvo (E-06)
            if filters.publico_alvo:
                norm_target = normalize_text(filters.publico_alvo)
                texto_item = normalize_text(f"{item.nome} {item.descricao} {item.categoria}")
                atende_publico = True
                if norm_target in ("geek", "nerd", "gamer"):
                    atende_publico = any(k in texto_item for k in ["geek", "nerd", "gamer", "jogos", "card games", "tcg", "rpg", "board game", "tabuleiro", "torneios e esports", "anime", "cinema"])
                elif norm_target in ("familia", "infantil"):
                    atende_publico = item.adequado_criancas is True or any(k in texto_item for k in ["infantil", "crianca", "familia", "oficina"])
                elif norm_target in ("jovem", "universitario"):
                    atende_publico = any(k in texto_item for k in ["festa", "musica", "balada", "vida noturna", "show", "dj", "esporte", "universit"])
                if not atende_publico:
                    continue

            # Filtro por Data Desejada (E-08: compatível com cinema e eventos com período)
            if filters.data_desejada:
                if item.sessao_data and item.sessao_data != filters.data_desejada:
                    if item.data_inicio and item.data_fim and (item.data_inicio <= filters.data_desejada <= item.data_fim):
                        pass
                    else:
                        continue
                elif item.data_inicio and item.data_fim:
                    if not (item.data_inicio <= filters.data_desejada <= item.data_fim):
                        continue
                elif item.data_inicio and not item.data_fim:
                    if item.data_inicio > filters.data_desejada:
                        continue

            result.append(item)

        if excluded_for_children_unverified > 0:
            warnings.append(
                f"{excluded_for_children_unverified} opções foram desconsideradas por não terem confirmação expressa de adequação infantil."
            )

        return result
