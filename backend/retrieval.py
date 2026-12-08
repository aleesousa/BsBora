"""Recuperação semântica e inspeção independente: python -m backend.retrieval 'pergunta'."""

import argparse
import asyncio
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
import hashlib
import json
import logging
import math
import re
import sys
from time import perf_counter
from typing import Literal
import unicodedata

import httpx
from pydantic import BaseModel, Field

from .config import Settings
from .contracts import EventTour, SearchRequest, Tour
from .contracts import today_local
from .cinema import load_cinema
from .events_adapter import load_events
from .event_search import STOPWORDS, event_filters, event_similarities, event_words, happens_on, topic_text
from .embedding_profile import INPUT_VERSION, document_input, model_digest, query_input
from .embeddings import EmbeddingError, embed_texts
from .errors import AssistantError
from .search_documents import PROCESSING_VERSION, SearchDocument, build_document
from .calendar_queries import is_calendar_only
from .grounding import normalized
from .intent import EVENTO_FORTE
from .planning import asks_to_schedule, SCHEDULE_VERBS

logger = logging.getLogger(__name__)


class SearchMatch(SearchDocument):
    similarity: float | None
    text_score: int | None = None


class SearchResult(BaseModel):
    status: Literal["ok", "no_match", "catalog_empty"]
    query: str
    effective_query: str
    catalog_table: str
    model: str
    model_digest: str
    processing_version: str = PROCESSING_VERSION
    input_version: str = INPUT_VERSION
    match_count: int
    min_similarity: float
    published_count: int
    indexed_count: int
    elapsed_ms: float
    matches: list[SearchMatch]
    retrieval_method: Literal["semantic", "catalog_text", "hybrid"] = "semantic"
    catalog_tables: list[str] = Field(default_factory=list)
    event_ranking: Literal["text", "hybrid", "text_fallback"] | None = None


def effective_query(request: SearchRequest, *, include_hints: bool = True) -> str:
    normalized = unicodedata.normalize("NFKD", request.message.casefold())
    normalized = "".join(char for char in normalized if not unicodedata.combining(char))
    reference = re.search(r"\b(esse|essa|desse|dessa|nesse|nessa|dele|dela|la)\b", normalized)
    followup = re.fullmatch(
        r"(?:e )?(?:(?:qual (?:e )?o |qual (?:e )?a |o |a ))?"
        r"(?:endereco|horario|preco|duracao|acessibilidade)(?:\s*[?!.])?", normalized.strip(),
    )
    previous = next((message.content for message in reversed(request.history) if message.role == "user"), None)
    scheduling_followup = (asks_to_schedule(request.message) or (previous and asks_to_schedule(previous))) and is_calendar_only(
        re.sub(rf"\b(?:{SCHEDULE_VERBS}|por favor|sim|entao|manha|tarde|noite)\b", "", normalized))
    if reference or followup or scheduling_followup:
        if previous:
            return f"Pergunta atual: {request.message}\nReferência da conversa: {previous[:300]}"
    # Os atalhos da interface descrevem preferências sem mencionar passeios.
    # Explicitar esse contexto melhora a busca sem mudar a mensagem enviada ao chat.
    hints = {
        "quero gastar pouco": "Procuro passeios gratuitos ou baratos no Distrito Federal.",
        "quero natureza": "Procuro parques e passeios ao ar livre no Distrito Federal.",
        "quero cultura": "Procuro passeios culturais no Distrito Federal, como centros culturais, cinema e monumentos.",
    }
    hint = hints.get(normalized.strip().rstrip(".!?")) if include_hints else None
    if hint:
        return f"{request.message}\n{hint}"
    return request.message


def parse_result(data, request: SearchRequest, query: str, settings: Settings, digest: str, elapsed: float) -> SearchResult:
    invalid = "A busca retornou dados inconsistentes. Tente novamente mais tarde."
    if not isinstance(data, dict):
        raise AssistantError(502, invalid)
    published, indexed, matches = data.get("published_count"), data.get("indexed_count"), data.get("matches")
    if (type(published) is not int or type(indexed) is not int or published < 0 or not 0 <= indexed <= published
            or not isinstance(matches, list) or len(matches) > settings.retrieval_match_count):
        raise AssistantError(502, invalid)
    if data.get("status") == "index_not_ready" and indexed < published and not matches:
        raise AssistantError(503, "A busca do catálogo está sendo atualizada. Tente novamente mais tarde.")
    if ((data.get("status") == "catalog_empty" and (published != 0 or indexed != 0 or matches))
            or (data.get("status") == "ok" and (published == 0 or published != indexed))
            or data.get("status") not in {"catalog_empty", "ok"}):
        raise AssistantError(502, invalid)
    parsed, seen = [], set()
    last_similarity = 1.0
    try:
        for row in matches:
            score = row["similarity"]
            if (type(score) not in {int, float} or not math.isfinite(score)
                    or not settings.retrieval_min_similarity <= score <= last_similarity):
                raise ValueError("Pontuação incompatível com o limiar ou a ordenação.")
            tour = Tour.model_validate(row["metadata"])
            document = build_document(tour, settings)
            expected = document.model_dump(exclude={"catalog_source"})
            if any(row.get(key) != value for key, value in expected.items()):
                raise ValueError("Documento divergente do catálogo.")
            profile = {"embedding_model": settings.ollama_embedding_model, "embedding_model_digest": digest,
                       "embedding_dimensions": 768, "embedding_input_version": INPUT_VERSION,
                       "embedding_input_hash": hashlib.sha256(document_input(document).encode("utf-8")).hexdigest()}
            if any(row.get(key) != value for key, value in profile.items()) or document.document_id in seen:
                raise ValueError("Perfil divergente ou documento repetido.")
            seen.add(document.document_id)
            parsed.append(SearchMatch(**document.model_dump(), similarity=score))
            last_similarity = score
    except (KeyError, TypeError, ValueError) as exc:
        raise AssistantError(502, invalid) from exc
    status = "catalog_empty" if data["status"] == "catalog_empty" else ("ok" if parsed else "no_match")
    return SearchResult(status=status, query=request.message, effective_query=query, catalog_table=settings.catalog_table,
                        model=settings.ollama_embedding_model, model_digest=digest,
                        match_count=settings.retrieval_match_count, min_similarity=settings.retrieval_min_similarity,
                        published_count=published, indexed_count=indexed, elapsed_ms=round(elapsed * 1000, 2),
                        catalog_tables=[settings.catalog_table], matches=parsed)


async def search_semantic(request: SearchRequest, settings: Settings, client: httpx.AsyncClient) -> SearchResult:
    settings.validate()
    if settings.catalog_source != "supabase" or not settings.catalog_configured:
        raise AssistantError(503, "A busca vetorial exige o catálogo Supabase configurado.")
    if settings.ollama_embedding_model != "embeddinggemma:300m" or settings.ollama_embedding_dimensions != 768:
        raise AssistantError(503, "O modelo de busca está incompatível com o índice do catálogo.")
    start = perf_counter()
    query = effective_query(request)
    try:
        digest = await model_digest(settings, client)
        vector = (await embed_texts([query_input(query)], settings, client))[0]
        if await model_digest(settings, client) != digest:
            raise EmbeddingError("Modelo alterado durante a consulta.")
    except EmbeddingError as exc:
        raise AssistantError(503, "Não foi possível preparar a busca no modelo de embeddings. Tente novamente.") from exc
    try:
        response = await client.post(f"{settings.supabase_url}/rest/v1/rpc/buscar_passeios", json={
            "p_catalog_table": settings.catalog_table, "p_query_embedding": vector,
            "p_model": settings.ollama_embedding_model, "p_model_digest": digest,
            "p_processing_version": PROCESSING_VERSION, "p_input_version": INPUT_VERSION,
            "p_match_count": settings.retrieval_match_count, "p_min_similarity": settings.retrieval_min_similarity,
        }, headers={"apikey": settings.supabase_publishable_key}, timeout=12)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise AssistantError(503, "Não foi possível consultar a busca do catálogo. Tente novamente mais tarde.") from exc
    try:
        data = response.json()
    except ValueError as exc:
        raise AssistantError(502, "A busca retornou uma resposta inválida. Tente novamente mais tarde.") from exc
    return parse_result(data, request, query, settings, digest, perf_counter() - start)


def normalized_text(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", value.casefold()) if not unicodedata.combining(c))


async def search_cinema(request: SearchRequest, settings: Settings, client: httpx.AsyncClient,
                        *, require_subject: bool = False) -> SearchResult:
    start = perf_counter()
    tours = await load_cinema(settings, client)
    query = effective_query(request, include_hints=False)
    text = normalized_text(query)
    dates = set(request.requested_dates)
    if not dates:
        for value in re.findall(r"\b\d{4}-\d{2}-\d{2}\b", text):
            try:
                dates.add(date.fromisoformat(value))
            except ValueError:
                raise AssistantError(422, "Informe uma data válida para consultar as sessões.")
        for day, month, year in re.findall(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\b", text):
            try:
                dates.add(date(int(year or today_local().year), int(month), int(day)))
            except ValueError:
                raise AssistantError(422, "Informe uma data válida para consultar as sessões.")
        if re.search(r"\bhoje\b", text):
            dates.add(today_local())
        if re.search(r"\bamanha\b", text):
            dates.add(today_local() + timedelta(days=1))
    weekdays = {"segunda": 0, "terca": 1, "quarta": 2, "quinta": 3, "sexta": 4, "sabado": 5, "domingo": 6}
    selected_weekdays = {number for word, number in weekdays.items() if re.search(rf"\b{word}\b", text)}
    if "fim de semana" in text:
        selected_weekdays.update((5, 6))
    times = set()
    for match in re.finditer(r"\b([01]?\d|2[0-3])(?:h([0-5]\d)?|:([0-5]\d))\b", text):
        times.add(f"{int(match[1]):02d}:{int(match[2] or match[3] or 0):02d}")
    stopwords = set("quero queria gostaria saber quais qual que como onde quando quanto custa custam tem temos tenho esta estao esse essa desse dessa nesse nessa dele dela para por com sem uma uns umas dos das nos nas meu meus minha minhas voce pode poderia sugerir sugira sugestao sugestoes indique indicar ver assistir ir fazer encontrar procure procurar mostre mostrar listar lista sobre sao sera seria hoje amanha dia dias feira segunda terca quarta quinta sexta sabado domingo horario horarios preco precos endereco duracao classificacao referencia conversa pergunta atual cinema cinemas filme filmes sessao sessoes programacao cartaz brasilia distrito federal opcoes opcao passeio passeios role roles disponivel disponiveis barato baratos barata baratas economico economicos gastar pouco gratuito gratuitos gratis ingresso ingressos noite tarde manha".split())
    stopwords.update("marque marca marcar agende agenda agendar adicione adiciona adicionar inclua inclui incluir coloque coloca colocar roteiro roteiros favor entao".split())
    terms = {word for word in re.findall(r"[a-z]{3,}", text) if word not in stopwords}
    terms -= {"fim", "semana", "familia", "criancas", "mais", "menos", "melhor", "melhores", "algum", "alguma", "alguns", "algumas"}
    if request.requested_dates:
        terms -= set("depois proxima proximo proximas proximos neste nesse mes todos todas livre livres janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro".split())
    periods = {period for period in ("manha", "tarde", "noite") if re.search(rf"\b{period}\b", text)}
    # 'amanhã' é uma data; o token 'manha' só corresponde ao período literal.
    cheap = bool(re.search(r"\b(barat\w*|economic\w*|pouco)\b", text))
    free = bool(re.search(r"\b(gratis|gratuit\w*)\b", text))
    ranked = []
    cinema_subject = bool(re.search(r"\b(cinema|cinemas|cine|filme|filmes|sessao|sessoes|cartaz)\b", text))
    for tour in tours:
        # Em um catálogo misto, preço/data por si só não tornam cinema relevante.
        if require_subject and not terms and not cinema_subject:
            continue
        if dates and tour.sessao_data not in dates:
            continue
        if selected_weekdays and tour.sessao_data.weekday() not in selected_weekdays:
            continue
        if times and tour.sessao_horario.strftime("%H:%M") not in times:
            continue
        if periods and tour.sessao_periodo not in periods:
            continue
        if free and tour.preco_maximo != 0:
            continue
        words = set(re.findall(r"[a-z]{3,}", normalized_text(f"{tour.nome} {tour.descricao} {tour.endereco or ''}")))
        score = len(terms & words)
        if terms and not score:
            continue
        ranked.append((tour, score))
    ranked.sort(key=lambda item: (
        -item[1], bool(request.preferred_dates) and item[0].sessao_data not in request.preferred_dates,
        item[0].preco_maximo if cheap and item[0].preco_maximo is not None else Decimal("Infinity") if cheap else 0,
        item[0].sessao_data, item[0].sessao_horario, item[0].codigo,
    ))
    # Primeiro mostra variedade de filmes/cinemas, depois outros horários.
    unique, remaining, seen = [], [], set()
    for tour, score in ranked:
        key = (tour.nome, tour.sessao_data)
        (remaining if key in seen else unique).append((tour, score))
        seen.add(key)
    matches = [SearchMatch(**build_document(tour, settings).model_dump(), similarity=None, text_score=score)
               for tour, score in (unique + remaining)[:settings.retrieval_match_count]]
    return SearchResult(
        status="ok" if matches else "no_match" if tours else "catalog_empty", query=request.message,
        effective_query=query, catalog_table="sessoes_cinema", catalog_tables=["sessoes_cinema"],
        model="", model_digest="", match_count=settings.retrieval_match_count, min_similarity=0,
        published_count=len(tours), indexed_count=0, elapsed_ms=round((perf_counter() - start) * 1000, 2),
        matches=matches, retrieval_method="catalog_text",
    )


async def search_events(
    request: SearchRequest, settings: Settings, client: httpx.AsyncClient, *, tours: list[EventTour] | None = None,
) -> SearchResult:
    start = perf_counter()
    filters = event_filters(request)
    if tours is None:
        tours = await load_events(settings, client)
    query = effective_query(request, include_hints=False)
    topic = topic_text(query)
    terms = event_words(topic) - STOPWORDS
    eligible = [tour for tour in tours if tour.publicado and filters.allows(tour)]
    similarities = [None] * len(eligible)
    ranking, digest = "text", ""
    if settings.event_ranking == "hybrid" and eligible and terms:
        try:
            similarities, digest = await event_similarities(topic, eligible, settings, client)
            ranking = "hybrid"
        except EmbeddingError as exc:
            logger.warning("Busca de eventos usando palavras após falha no Ollama: %s", exc)
            ranking = "text_fallback"

    ranked = []
    for tour, similarity in zip(eligible, similarities, strict=True):
        description = f"{tour.nome} {tour.descricao} {tour.categoria} {tour.endereco or ''} {tour.regiao_administrativa}"
        text_score = len(terms & event_words(normalized_text(description)))
        if terms and not text_score and (similarity is None or similarity < settings.retrieval_min_similarity):
            continue
        # Combina cobertura das palavras (0–1) com o cosseno real. A similaridade
        # pode recuperar candidatos sem palavras em comum acima do limiar.
        score = text_score if similarity is None else 0.25 * (text_score / len(terms)) + 0.75 * similarity
        preferred = bool(request.preferred_dates) and not happens_on(tour, request.preferred_dates)
        ranked.append((tour, text_score, similarity, score, preferred))
    ranked.sort(key=lambda item: (-item[3], item[4], item[0].data_inicio or date.max, item[0].codigo))
    matches, seen = [], set()
    for tour, score, similarity, _, _ in ranked:
        key = (normalized_text(tour.nome), normalized_text(tour.endereco or tour.regiao_administrativa))
        if key in seen:
            continue
        seen.add(key)
        matches.append(SearchMatch(**build_document(tour, settings).model_dump(), similarity=similarity, text_score=score))
        if len(matches) == settings.retrieval_match_count:
            break
    return SearchResult(
        status="ok" if matches else "no_match" if tours else "catalog_empty", query=request.message,
        effective_query=query, catalog_table=settings.catalog_table, catalog_tables=list(settings.enabled_tables),
        model=settings.ollama_embedding_model if digest else "", model_digest=digest,
        match_count=settings.retrieval_match_count, min_similarity=settings.retrieval_min_similarity if digest else 0,
        published_count=len(tours), indexed_count=0, elapsed_ms=round((perf_counter() - start) * 1000, 2),
        matches=matches, retrieval_method="hybrid" if digest else "catalog_text", event_ranking=ranking,
    )


async def search(request: SearchRequest, settings: Settings, client: httpx.AsyncClient) -> SearchResult:
    settings.validate()
    if settings.catalog_source != "supabase" or not settings.catalog_configured:
        raise AssistantError(503, "Configure a conexão pública do Supabase para consultar o catálogo.")
    results = []
    event_tables = tuple(t for t in settings.enabled_tables if t in ("eventos_sympla", "eventos_brasilia", "locais_osm"))
    topic = normalized(effective_query(request, include_hints=False))
    if event_tables and re.search(EVENTO_FORTE, topic) and not re.search(r"\b(?:cinemas?|cine|filmes?|sessoes?)\b", topic):
        return await search_events(request, replace(settings, catalog_table=event_tables[0], catalog_tables=event_tables), client)
    events_loaded = False
    for table in settings.enabled_tables:
        source = replace(settings, catalog_table=table, catalog_tables=())
        if table in event_tables:
            if not events_loaded:
                results.append(await search_events(request, replace(source, catalog_tables=event_tables), client))
                events_loaded = True
            continue
        result = await (search_cinema(request, source, client, require_subject=len(settings.enabled_tables) > 1)
                        if table == "sessoes_cinema"
                        else search_semantic(request, source, client))
        results.append(result)
    if len(results) == 1:
        return results[0]
    # Intercala as fontes sem comparar contagem de termos com similaridade vetorial.
    matches = [result.matches[i] for i in range(settings.retrieval_match_count)
               for result in results if i < len(result.matches)][:settings.retrieval_match_count]
    if len({match.codigo for match in matches}) != len(matches):
        raise AssistantError(503, "Há códigos duplicados entre as fontes consultadas. Revise o catálogo.")
    return results[0].model_copy(update={
        "status": "ok" if matches else "catalog_empty" if all(r.status == "catalog_empty" for r in results) else "no_match",
        "catalog_tables": list(settings.enabled_tables), "retrieval_method": "hybrid",
        "event_ranking": next((r.event_ranking for r in results if r.event_ranking), None),
        "matches": matches, "published_count": sum(r.published_count for r in results),
        "indexed_count": sum(r.indexed_count for r in results), "elapsed_ms": sum(r.elapsed_ms for r in results),
    })


def main(argv=None):
    parser = argparse.ArgumentParser(description="Inspeciona evidências e pontuações sem chamar o Qwen.")
    parser.add_argument("message")
    parser.add_argument("--min-similarity", type=float)
    parser.add_argument("--match-count", type=int)
    parser.add_argument("--event-ranking", choices=("text", "hybrid"))
    args = parser.parse_args(argv)

    async def run():
        settings = Settings.from_env()
        overrides = {}
        if args.min_similarity is not None:
            overrides["retrieval_min_similarity"] = args.min_similarity
        if args.match_count is not None:
            overrides["retrieval_match_count"] = args.match_count
        if args.event_ranking:
            overrides["event_ranking"] = args.event_ranking
        settings = replace(settings, **overrides)
        async with httpx.AsyncClient(trust_env=False) as client:
            return await search(SearchRequest(message=args.message), settings, client)

    try:
        result = asyncio.run(run())
    except (AssistantError, ValueError) as exc:
        detail = exc.message if isinstance(exc, AssistantError) else str(exc)
        print(f"Falha na recuperação: {detail}\nConfira o Ollama, a migração 20261105000200 e a atualização do índice.", file=sys.stderr)
        return 1
    print(result.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
