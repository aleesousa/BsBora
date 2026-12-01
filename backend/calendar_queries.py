"""Resolve datas explícitas e relativas sem depender do catálogo ou da IA."""

from datetime import date, timedelta
import re
import unicodedata

MONTHS = ("janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho",
          "agosto", "setembro", "outubro", "novembro", "dezembro")
WEEKDAYS = ("segunda", "terca", "quarta", "quinta", "sexta", "sabado", "domingo")


def calendar_dates(message, context, today):
    return resolve_dates(message, today, context.month, context.free_dates)


def resolve_dates(message, today, month_key, free_dates=(), *, strict=False):
    text = "".join(c for c in unicodedata.normalize("NFKD", message.lower()) if not unicodedata.combining(c))
    dates = set()
    invalid_date = False
    year, month = map(int, month_key.split("-"))

    def add(y, m, d):
        nonlocal invalid_date
        try:
            dates.add(date(int(y), int(m), int(d)))
        except ValueError:
            invalid_date = True  # Datas inexistentes não viram dias de outro mês.

    if re.search(r"\b(?:dias?|datas?)\s+(?:que\s+(?:tenho|estou)\s+)?(?:livres?|disponiveis)\b", text):
        dates.update(free_dates)
    for match in re.finditer(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)", text):
        add(*match.groups())
    for match in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{4}))?(?![\d/])", text):
        d, m, y = match.groups()
        add(y or year, m, d)
    names = "|".join(MONTHS)
    for match in re.finditer(rf"\b(\d{{1,2}})\s+de\s+({names})(?:\s+de\s+(\d{{4}}))?\b", text):
        d, m, y = match.groups()
        add(y or year, MONTHS.index(m) + 1, d)
    # "Dia 14" usa o mês que está selecionado na interface.
    for match in re.finditer(rf"\bdia\s+(\d{{1,2}})(?![\d/\-]|\s+de\s+(?:{names})\b)", text):
        add(year, month, match.group(1))
    if "depois de amanha" in text:
        dates.add(today + timedelta(days=2))
        text = text.replace("depois de amanha", "")
    for word, offset in (("hoje", 0), ("amanha", 1), ("ontem", -1)):
        if re.search(rf"\b{word}\b", text):
            dates.add(today + timedelta(days=offset))
    named_month = next((i + 1 for i, name in enumerate(MONTHS) if re.search(rf"\b{name}\b", text)), None)
    has_specific_dates = bool(dates)
    for weekday, name in enumerate(WEEKDAYS):
        if has_specific_dates:
            break
        if not re.search(rf"\b{name}(?:-feira)?s?\b", text):
            continue
        if named_month or re.search(r"\b(?:todos|todas|quais|neste mes|esse mes|deste mes)\b", text):
            explicit_year = re.search(r"\b(20\d{2})\b", text)
            first = date(int(explicit_year.group(1)) if explicit_year else year, named_month or month, 1)
            day = first
            while day.month == first.month:
                if day.weekday() == weekday:
                    dates.add(day)
                day += timedelta(days=1)
        else:
            offset = (weekday - today.weekday()) % 7
            dates.add(today + timedelta(days=offset or (7 if "proxim" in text else 0)))
    if "fim de semana" in text and not dates:
        saturday = today + timedelta(days=(5 - today.weekday()) % 7)
        dates.update((saturday, saturday + timedelta(days=1)))
    if not dates and re.search(r"\bproxima semana\b", text):
        monday = today + timedelta(days=7 - today.weekday())
        dates.update(monday + timedelta(days=i) for i in range(7))
    if named_month and not dates and not invalid_date:
        explicit_year = re.search(r"\b(20\d{2})\b", text)
        day = date(int(explicit_year.group(1)) if explicit_year else year, named_month, 1)
        while day.month == named_month:
            dates.add(day)
            day += timedelta(days=1)
    if strict and invalid_date:
        raise ValueError("Informe uma data válida para consultar os eventos.")
    return sorted(dates)[:93]


def is_calendar_only(message):
    """Perguntas sobre passeios continuam passando pela busca do catálogo."""
    text = "".join(c for c in unicodedata.normalize("NFKD", message.lower()) if not unicodedata.combining(c))
    words = set(re.findall(r"[a-z]+", text))
    vocabulary = set((
        "a o as os e eh eu me de do da dos das em no na nos nas para por com que qual quais "
        "quando quanto quantos como mostre mostrar mostra veja ver quero queria gostaria poderia "
        "pode posso calendario data datas dia dias semana semanas mes meses ano anos "
        "hoje amanha ontem depois fim proxima proximo proximas proximos neste nessa nesse "
        "nessa desta deste dessa desse este esta esse essa todos todas meus minhas meu minha "
        "livre livres disponivel disponiveis tenho temos estou estamos sao ser sera serao "
        "cai caem cair ficam acontece ate entre feira feiras sabados domingos"
    ).split())
    vocabulary.update(MONTHS)
    vocabulary.update(WEEKDAYS)
    vocabulary.update(name + "s" for name in WEEKDAYS)
    return words <= vocabulary
