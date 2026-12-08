"""Filtros e sinais de relevância compartilhados pela busca de eventos."""

from collections import OrderedDict
from dataclasses import dataclass
from datetime import date, time
from decimal import Decimal
import math
import re
import unicodedata

import httpx

from .calendar_queries import MONTHS, WEEKDAYS, resolve_dates
from .config import Settings
from .contracts import EventTour, SearchRequest, period_for_hour, today_local
from .embedding_profile import model_digest, query_input
from .embeddings import EmbeddingError, embed_texts
from .errors import AssistantError
from .grounding import normalized
from .intent import REGIOES

FREE = re.compile(r"\b(?:gratis|gratuit\w*|de graca|sem custo|entrada franca)\b")
AMOUNT = r"\d+(?:[.,]\d{1,2})?"
PRICE = re.compile(rf"\b(?:ate|no maximo|orcamento de)\s+(?:r\$\s*({AMOUNT})(?![\d.,])|({AMOUNT})\s*reais\b)")
CLOCK = r"(?:[01]?\d|2[0-3])(?:h(?:[0-5]\d)?|:[0-5]\d)\b"
TIME_RANGE = re.compile(rf"\b(?:entre|das)\s+({CLOCK})\s+(?:e|as)\s+({CLOCK})")
TIME = re.compile(rf"\b(?:(a partir d[ae]s?|depois d[ae]s?|antes d[ae]s?|ate(?: as)?|as)\s+)?({CLOCK})")
PERIOD = re.compile(r"\b(?:(?:de|da|na|a|pela)\s+)?(manha|tarde|noite)\b")
REGION = re.compile(r"\b(?:em|no|na|nos|nas|regiao(?: administrativa)?(?: de| do| da)?)\s+("
                    + "|".join(map(re.escape, sorted(set(REGIOES) | set(REGIOES.values()), key=lambda x: (-len(x), x)))) + r")\b")
DATE_TEXT = re.compile(
    rf"\b(?:\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}/\d{{1,2}}(?:/\d{{4}})?|"
    rf"\d{{1,2}} de (?:{'|'.join(MONTHS)})(?: de \d{{4}})?|dia \d{{1,2}}|depois de amanha|"
    rf"fim de semana|proxima semana|hoje|amanha|ontem|{'|'.join(MONTHS)}|(?:{'|'.join(WEEKDAYS)})(?:-feira)?s?)\b"
)
STOPWORDS = set((
    "quero queria gostaria quais qual que como onde quando quanto custa tem para por com sem uma uns umas "
    "dos das nos nas meu minha pode poderia sugerir sugira sugestoes ver ir fazer encontrar mostre mostrar "
    "listar lista sobre sao sera dia dias horario horarios preco precos endereco brasilia distrito federal "
    "opcoes opcao passeio passeios evento eventos agenda cultural culturais programacao disponivel disponiveis "
    "ingresso ingressos proximo proxima neste nesse mes livres livre referencia atual pergunta conversa "
    "marque marcar agende agendar adicione adicionar inclua incluir coloque colocar roteiro roteiros favor entao"
).split())


def clock(value: str) -> time:
    hour, minute = value.replace(":", "h").split("h")
    return time(int(hour), int(minute or 0))


def fold(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", value.casefold()) if not unicodedata.combining(c))


@dataclass(frozen=True)
class EventFilters:
    dates: tuple[date, ...]
    regions: frozenset[str]
    periods: frozenset[str]
    hours: tuple[tuple[str, time], ...]
    free: bool
    price: Decimal | None

    def allows(self, tour: EventTour) -> bool:
        if self.dates and not happens_on(tour, self.dates):
            return False
        if self.regions and normalized(tour.regiao_administrativa) not in self.regions:
            return False
        if self.free and not tour.gratuito:
            return False
        if self.price is not None and (tour.preco_minimo is None or tour.preco_minimo > self.price):
            return False
        if self.hours or self.periods:
            start = tour.hora_inicio
            if start is None or (self.dates and tour.data_inicio not in self.dates):
                return False
            if self.periods and period_for_hour(start.hour) not in self.periods:
                return False
            if any(not compare_time(start, operator, value) for operator, value in self.hours):
                return False
        return True


def compare_time(start: time, operator: str, value: time) -> bool:
    if operator.startswith("a partir"):
        return start >= value
    if operator.startswith("depois"):
        return start > value
    if operator.startswith("antes"):
        return start < value
    if operator.startswith("ate"):
        return start <= value
    return (start.hour, start.minute) == (value.hour, value.minute)


def happens_on(tour: EventTour, dates: tuple[date, ...] | list[date]) -> bool:
    return tour.data_inicio is not None and any(
        tour.data_inicio <= day <= (tour.data_fim or tour.data_inicio) for day in dates
    )


def event_filters(request: SearchRequest) -> EventFilters:
    today = today_local()
    try:
        resolved = resolve_dates(request.message, today, today.strftime("%Y-%m"), request.preferred_dates, strict=True)
    except ValueError as exc:
        raise AssistantError(422, str(exc)) from exc
    dates = tuple(request.requested_dates or resolved)
    text = fold(request.message)
    regions = frozenset(normalized(REGIOES.get(region, region)) for region in REGION.findall(text))
    price = PRICE.search(text)
    maximum = Decimal((price[1] or price[2]).replace(",", ".")) if price else None
    text = PRICE.sub(" ", text)
    hours = []
    for start, end in TIME_RANGE.findall(text):
        hours.extend((("a partir", clock(start)), ("ate", clock(end))))
    hours.extend((operator, clock(value)) for operator, value in TIME.findall(TIME_RANGE.sub(" ", text)))
    return EventFilters(dates, regions, frozenset(PERIOD.findall(text)), tuple(hours), bool(FREE.search(text)), maximum)


def topic_text(query: str) -> str:
    text = fold(query)
    for expression in (DATE_TEXT, REGION, FREE, PRICE, TIME_RANGE, TIME, PERIOD):
        text = expression.sub(" ", text)
    text = re.sub(r"\br\$\s*\d+(?:[.,]\d+)?\b|\d+(?:[.,]\d+)?\s+reais\b", " ", text)
    return " ".join(text.split())


def event_words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]{3,}", text))


# Vetores de eventos ficam no processo local. O texto e a versão do modelo
# fazem parte da chave, de modo que mudanças dispensam reindexação no Supabase.
_event_vectors: OrderedDict[tuple, list[float]] = OrderedDict()
_MAX_CACHED = 2048
_BATCH_SIZE = 32


async def event_similarities(
    topic: str, tours: list[EventTour], settings: Settings, client: httpx.AsyncClient,
) -> tuple[list[float], str]:
    digest = await model_digest(settings, client)
    profile = (
        settings.embeddings_base_url, settings.ollama_embedding_model, settings.ollama_embedding_dimensions, digest,
    )
    inputs = [f"title: {tour.nome} | text: {tour.categoria}. {tour.local_nome or ''}" for tour in tours]
    vectors = {value: _event_vectors[(*profile, value)] for value in inputs if (*profile, value) in _event_vectors}
    missing = list(dict.fromkeys(value for value in inputs if value not in vectors))
    query_vector = (await embed_texts([query_input(topic)], settings, client))[0]
    for offset in range(0, len(missing), _BATCH_SIZE):
        batch = missing[offset:offset + _BATCH_SIZE]
        vectors.update(zip(batch, await embed_texts(batch, settings, client), strict=True))
    if await model_digest(settings, client) != digest:
        raise EmbeddingError("Modelo alterado durante a busca de eventos.")

    query_norm = math.hypot(*query_vector)
    scores = {}
    for value, vector in vectors.items():
        key = (*profile, value)
        _event_vectors[key] = vector
        _event_vectors.move_to_end(key)
        if len(_event_vectors) > _MAX_CACHED:
            _event_vectors.popitem(last=False)
        score = math.fsum(a * b for a, b in zip(query_vector, vector)) / (query_norm * math.hypot(*vector))
        scores[value] = max(-1.0, min(1.0, score))
    return [scores[value] for value in inputs], digest
