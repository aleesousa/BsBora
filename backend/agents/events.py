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
from ..contracts import CinemaTour, EventTour, SearchRequest, Tour, period_for_hour
from ..events_adapter import load_events
from ..retrieval import search
from .contracts import EventCandidate, EventsFilter, EventsResponse, WeatherForecast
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


def ordenar_candidatos(candidatos: list[EventCandidate], ranking: list[str] | None,
                       clima: WeatherForecast | None, query: str | None = None) -> list[EventCandidate]:
    posicoes = {codigo: i for i, codigo in enumerate(ranking or [])}
    termos = set(re.findall(r"[a-z]{3,}", normalize_text(query)))
    chove = bool(clima and clima.chove)

    def prioridade(candidato: EventCandidate):
        nome = set(re.findall(r"[a-z]{3,}", normalize_text(candidato.nome))) if termos else set()
        descricao = set(re.findall(r"[a-z]{3,}", normalize_text(candidato.descricao))) if termos else set()
        return (
            chove and candidato.ambiente != "coberto" and candidato.tipo != "cinema",
            posicoes.get(candidato.codigo, len(posicoes)),
            -len(termos & nome),
            -len(termos & descricao),
        )

    return sorted(candidatos, key=prioridade)


def confirma_acessibilidade(descricao: str | None, requisito: str) -> bool:
    evidencias = {
        "acessibilidade": r"(?:acessive[li]\w*|rampas?|elevador|acessibilidade confirmada)",
        "rampa": r"rampas?",
        "cadeira de rodas": r"(?:cadeiras? de rodas|cadeirantes?)",
    }
    evidencia = evidencias.get(requisito, re.escape(requisito))
    for trecho in re.split(r"[,;.\n]|\bmas\b", normalize_text(descricao)):
        if re.search(r"\b(?:nao|sem|indisponiv\w*|desconhecid\w*)\b", trecho):
            continue
        if re.search(rf"\b{evidencia}\b", trecho):
            return True
    return False


class EventsAgent:
    """Agente especialista em eventos, cinema e lazer do BSBora."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings.from_env()

    async def discover(self, filters: EventsFilter, client: httpx.AsyncClient | None = None, *,
                       ranking_codigos: list[str] | None = None,
                       previsao: WeatherForecast | None = None) -> EventsResponse:
        """Busca passeios e sessões no catálogo aplicando os filtros determinísticos solicitados."""
        if client is None:
            async with httpx.AsyncClient(trust_env=False) as auto_client:
                return await self.discover(filters, auto_client, ranking_codigos=ranking_codigos, previsao=previsao)

        all_tours: list[Tour] = []
        warnings: list[str] = []

        # 1. Recuperação: Se houver busca semântica em linguagem natural e Supabase configurado
        ranking = ranking_codigos
        if ranking is None and filters.query and self.settings.catalog_source == "supabase" and self.settings.catalog_configured:
            try:
                search_req = SearchRequest(
                    message=filters.query,
                    requested_dates=[filters.data_desejada] if filters.data_desejada else [],
                )
                search_res = await search(search_req, self.settings, client)
                ranking = [match.codigo for match in search_res.matches]
            except Exception as exc:
                warnings.append(f"A busca semântica não pôde ser completada: {exc}. Usando catálogo direto.")

        # 2. Recupera as fontes configuradas para filtrar também registros fora do top-k semântico.
        try:
            if self.settings.catalog_source == "demo":
                all_tours = await load_catalog(self.settings, client)
            else:
                tabelas_eventos = {"eventos_sympla", "eventos_brasilia"}
                tem_cinema = not filters.categorias or any(
                    normalize_text(c) == "entretenimento" for c in filters.categorias)
                for tabela in self.settings.enabled_tables:
                    fonte = replace(self.settings, catalog_table=tabela, catalog_tables=())
                    if tabela == "sessoes_cinema":
                        if tem_cinema:
                            all_tours.extend(await load_cinema(fonte, client))
                    elif tabela not in tabelas_eventos and not filters.somente_cinema:
                        all_tours.extend(await load_catalog(fonte, client, all_records=True))
                if not filters.somente_cinema and tabelas_eventos.intersection(self.settings.enabled_tables):
                    all_tours.extend(await load_events(self.settings, client))
        except Exception as exc:
            return EventsResponse(
                execution_id=filters.execution_id, situacao="erro", status="error",
                total_encontrados=0, candidatos=[], filtros_aplicados=filters,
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
            if isinstance(tour, EventTour) and data_inicio and data_fim in (None, data_inicio) and tour.hora_inicio is not None:
                sessao_data, sessao_horario = data_inicio, tour.hora_inicio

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
        filtered = self.filtrar_candidatos(candidates, filters, warnings)

        # 5. Consulta da ferramenta de Clima (Open-Meteo) para a RA e data do passeio
        weather_info = previsao
        if weather_info is None and filters.data_desejada and filters.checar_clima:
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
        if weather_info and weather_info.aviso:
            warnings.append(weather_info.aviso)
        if weather_info and weather_info.chove and filters.ambiente == "aberto":
            warnings.append(
                f"Alerta de Clima Desfavorável: há previsão de chuva em {weather_info.regiao} "
                f"em {weather_info.data:%d/%m/%Y}, para quando você solicitou um passeio ao ar livre."
            )

        # 6. Ordenação e limitação
        filtered = ordenar_candidatos(filtered, ranking, weather_info, filters.query)[:filters.limite]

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

    @staticmethod
    def filtrar_candidatos(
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
        ocupados = set(filters.periodos_ocupados)

        for item in candidates:
            # Exclusão de códigos anteriores (apoio à substituição e revisão por orçamento)
            if item.codigo in excluded_codes:
                continue
            if filters.somente_cinema and item.tipo != "cinema":
                continue
            if len(ocupados) == 3 or filters.periodo in ocupados:
                continue
            if (item.tipo == "cinema" or item.sessao_data or item.sessao_horario is not None):
                if not item.sessao_data or item.sessao_horario is None:
                    continue
                if filters.data_desejada and item.sessao_data != filters.data_desejada:
                    continue
                periodo = period_for_hour(item.sessao_horario.hour)
                if periodo in ocupados or (filters.periodo and periodo != filters.periodo):
                    continue
                if filters.sessao_horario is not None and (
                    item.sessao_horario.hour, item.sessao_horario.minute
                ) != (filters.sessao_horario.hour, filters.sessao_horario.minute):
                    continue
            if filters.duracao_maxima_minutos is not None and (
                not item.duracao_estimada_minutos or item.duracao_estimada_minutos > filters.duracao_maxima_minutos
            ):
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
            if norm_access and not confirma_acessibilidade(item.acessibilidade, norm_access):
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

            if filters.entrada_gratuita and (item.preco_minimo != 0 or item.preco_maximo != 0):
                continue

            # O teto financeiro mantém preços desconhecidos para a avaliação de pendências.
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
