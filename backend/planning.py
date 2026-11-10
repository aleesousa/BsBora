"""Reconhece pedidos de inclusão na agenda, sem delegar a autorização ao modelo."""

from dataclasses import dataclass
from datetime import date
import re
import unicodedata

from .calendar_queries import calendar_dates, is_calendar_only

SCHEDULE_VERBS = (r"(?:mar(?:ca|car|que)|agend(?:ar|e)|agenda(?=\s+(?:esse|essa|o|a|um|uma|pra|para|no dia)\b)"
                  r"|adicion(?:a|ar|e)|inclu(?:a|ir|i)|colo(?:ca|car|que))")


def normalized(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def asks_to_schedule(text):
    text = normalized(text)
    if re.search(rf"\b(?:nao|nunca|sem)\s+(?:\w+\s+){{0,3}}{SCHEDULE_VERBS}\b", text):
        return False
    if re.search(r"\bcomo\b", text) or re.search(r"\b(?:antes de|antes que|se eu|quando eu)\b", text):
        return False
    return bool(re.search(rf"\b{SCHEDULE_VERBS}\b", text))


@dataclass(frozen=True)
class SchedulingIntent:
    requested: bool
    dates: tuple[date, ...] = ()
    period: str | None = None


def scheduling_intent(request, today):
    text = normalized(request.message)
    dates = calendar_dates(request.message, request.context, today)
    previous = next((m.content for m in reversed(request.history) if m.role == "user"), "")
    requested = asks_to_schedule(request.message)
    # Uma resposta como "dia 14 à tarde" completa o pedido anterior sem outra ida ao calendário.
    date_answer = (bool(dates) and not re.search(r"\b(?:qual|quais|quando|como|cai|que dia)\b", text)
                   and is_calendar_only(re.sub(r"\b(?:manha|tarde|noite)\b", "", text)))
    if not requested and date_answer and asks_to_schedule(previous):
        requested = not calendar_dates(previous, request.context, today)
    if requested and not dates and not re.search(r"\d", text):
        previous_dates = calendar_dates(previous, request.context, today)
        if len(previous_dates) == 1:
            dates = previous_dates
    periods = [p for p in ("manha", "tarde", "noite") if re.search(rf"\b{p}\b", text)]
    return SchedulingIntent(requested, tuple(dates) if requested else (), periods[0] if len(periods) == 1 else None)
