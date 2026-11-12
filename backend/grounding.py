"""Seleção de locais e respostas factuais a partir dos campos do catálogo.

Não usa gabaritos nem tenta provar a correção de prosa livre. Nas consultas
diretas cobertas, o servidor monta a resposta com os valores do local citado.
"""

from dataclasses import dataclass
from decimal import Decimal
import re
import unicodedata

from .contracts import CinemaTour, Tour


GROUNDING_VERSION = "local-campos-v2"
RAG_POLICIES = ("legacy", "selected", "validated")
STOPWORDS = set("a o as os de da do das dos e em no na nos nas para por com um uma".split())
GENERIC_NAMES = set("museu parque centro cultural historico espaco brasilia distrito federal".split())


def normalized(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(c for c in value if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", value))


def name_aliases(tour: Tour) -> set[str]:
    """Nomes e siglas derivados do próprio cadastro, sem mapa de gabaritos."""
    names = [tour.nome, re.sub(r"\([^)]*\)", "", tour.nome)]
    names.extend(re.findall(r"\(([^)]+)\)", tour.nome))
    if isinstance(tour, CinemaTour):
        names.append(tour.cinema_nome)
    aliases = {normalized(name) for name in names if name.strip()}
    aliases.update(normalized(word) for word in re.findall(r"\b[A-ZÁÉÍÓÚÇ]{2,6}\b", tour.nome))
    for name in names:
        words = [word for word in normalized(name).split() if word not in STOPWORDS]
        # A cidade costuma ser omitida nas siglas: Centro Cultural Banco do Brasil → CCBB.
        if words and words[-1] == "brasilia":
            words = words[:-1]
        if 3 <= len(words) <= 6:
            aliases.add("".join(word[0] for word in words))
    return {alias for alias in aliases if len(alias) >= 3}


@dataclass
class PlaceSelection:
    tours: list[Tour]
    status: str = "retrieval"

    @property
    def codes(self) -> list[str]:
        return [tour.codigo for tour in self.tours]


def select_places(question: str, tours: list[Tour]) -> PlaceSelection:
    """Restringe apenas menções reconhecíveis; mantém a busca para recomendações.

    A similaridade vetorial não é uma prova de identidade. Nomes ausentes e
    menções ambíguas nunca são resolvidos escolhendo simplesmente o primeiro hit.
    """
    query = normalized(question)
    if re.search(r"\b(parecid\w*|semelhant\w*|alternativ\w*|outros?|outras?)\b", query):
        return PlaceSelection(tours)
    mentions: list[tuple[Tour, int, int]] = []
    for tour in tours:
        spans = [match.span() for alias in name_aliases(tour) | {normalized(tour.codigo)}
                 for match in re.finditer(rf"(?<!\w){re.escape(alias)}(?!\w)", query)]
        if spans:
            start, end = max(spans, key=lambda span: span[1] - span[0])
            mentions.append((tour, start, end))
    # Uma menção completa prevalece sobre um nome curto contido nela.
    mentions = [(tour, start, end) for tour, start, end in mentions
                if not any(s <= start and end <= e and e - s > end - start
                           for _, s, e in mentions)]
    if mentions:
        def identity(tour):
            return normalized(tour.nome), normalized(tour.endereco or tour.regiao_administrativa)

        ambiguous = any(start == s and end == e and identity(tour) != identity(other)
                        for tour, start, end in mentions for other, s, e in mentions)
        return PlaceSelection([tour for tour, _, _ in mentions], "ambiguous" if ambiguous else "named")

    # Aceita abreviações como "Catedral de Brasília" somente se houver palavras
    # distintivas e cobertura suficiente do nome. Não aproxima erros de digitação.
    query_tokens = [word for word in query.split() if word not in STOPWORDS]
    query_words = set(query_tokens)
    candidates = []
    for tour in tours:
        name_words = [word for word in normalized(re.sub(r"\([^)]*\)", "", tour.nome)).split()
                      if word not in STOPWORDS]
        if not name_words:
            continue
        words = set(name_words)
        common = words & query_words
        if (len(common) >= 2 and len(common) / len(words) >= 2 / 3 and common - GENERIC_NAMES
                and name_words[0] in common and name_words[-1] in common):
            start = query_tokens.index(name_words[0])
            end = next((i for i in range(start, len(query_tokens)) if query_tokens[i] == name_words[-1]), None)
            if end is None:
                continue
            if any(word not in words for word in query_tokens[start:end + 1]):
                continue
            candidates.append(tour)
    if candidates:
        names = {(normalized(tour.nome), normalized(tour.endereco or tour.regiao_administrativa))
                 for tour in candidates}
        return PlaceSelection(candidates, "named" if len(names) == 1 else "ambiguous")
    return PlaceSelection(tours)


def requested_fields(question: str) -> list[str]:
    """Reconhece consultas de campos; serviços e programação exigem outra evidência."""
    query = normalized(question)
    # O preço de entrada não responde ao preço de almoço, transporte ou serviços.
    # Horário do local também não comprova o horário de cada evento ou sessão.
    if re.search(r"\b(prato|almoco|refeicao|consumo|valet|manobrista|onibus|passagem|libras|"
                 r"exposicao permanente|sessao das|horario da sessao|horarios das sessoes)\b", query):
        return []
    fields = []
    if re.search(r"\b(preco|precos|ingresso|ingressos|custa|custam|cobra|gratuit\w*|gratis|pagar|pag[oa]s?)\b|"
                 r"entrada franca|de graca|sem custo|taxa de entrada", query):
        fields.append("preco_maximo" if "maximo" in query else
                      "preco_minimo" if "minimo" in query else "preco_entrada")
    elif re.search(r"\bvalor\b.*\b(entrada|entrar)\b", query):
        fields.append("preco_entrada")
    if re.search(r"\b(horario|horarios|funciona|funcionamento)\b|dias de visitacao|dias da semana", query):
        fields.append("horarios")
    if re.search(r"\bonde (fica|esta)|\b(endereco|localizado|localizada|localizacao)\b", query):
        fields.append("endereco")
    if re.search(r"\b(acessibilidade|acessivel|acessiveis|rampa|rampas|cadeira de rodas)\b", query):
        fields.append("acessibilidade")
    if re.search(r"\b(duracao|demora)|quanto tempo", query):
        fields.append("duracao_estimada_minutos")
    if re.search(r"\b(crianca|criancas|infantil|filhos?|filhas?|bebes?)\b", query):
        fields.append("adequado_criancas")
    if re.search(r"\b(fonte|fontes|url|link)\b", query):
        fields.append("fonte_url")
    return fields


def money(value: Decimal) -> str:
    return f"R$ {value:.2f}".replace(".", ",")


def general_free_entry(rule: str) -> bool:
    """Reconhece gratuidade geral explícita, sem estender isenções a outros públicos.

    Textos não reconhecidos continuam sendo exibidos integralmente. Não extraímos
    números nem inferimos gratuidade pela simples presença de 'grátis' no texto.
    """
    clauses = [normalized(clause) for clause in re.split(r"[.;!\n]+", rule) if normalized(clause)]
    free = (
        r"(?:(?:a |o |as |os )?(?:entrada|acesso|ingressos?|visitas?|visitacao|museu|parque|local)"
        r" (?:e |sao )?)?(?:gratuit[oa]s?|gratis|franc[oa]s?|de graca|sem custo)"
        r"(?: para (?:todos(?: os visitantes)?|o publico(?: em geral)?|visitantes)|"
        r" ao publico(?: em geral)?| conforme (?:o )?(?:dataset|cadastro|catalogo)(?: de origem)?)?"
    )
    no_charge = r"(?:sem (?:taxa|cobranca) de entrada|nao ha (?:taxa|cobranca) de entrada)"
    found = False
    for clause in clauses:
        if re.fullmatch(f"(?:{free}|{no_charge})", clause):
            found = True
            continue
        # Custos de consumo e transporte não alteram a regra de acesso ao local.
        if (re.match(r"(?:consumo|transporte|alimentacao|comidas?|bebidas?|produtos?|paes|doces|"
                     r"estacionamento|outros gastos)\b", clause)
                and not re.search(r"\b(entrada|ingresso|ingressos|visita|visitas|visitacao|acesso|"
                                  r"obrigatori\w*|minimo|condicionad\w*|mediante|somente|apenas)\b", clause)):
            continue
        return False
    return found


def render_price(tour: Tour, field: str) -> str:
    low, high = tour.preco_minimo, tour.preco_maximo
    rule = (tour.regras_preco or "").strip()
    if normalized(rule) in {"nao informado", "nao informada", "desconhecido", "desconhecida", "null"}:
        rule = ""
    free = bool(rule) and general_free_entry(rule)
    positive = any(value is not None and value > 0 for value in (low, high))
    if low is not None and high is not None and high < low:
        answer = "O preço de entrada possui valores inconsistentes no catálogo; não posso confirmá-lo."
    elif free and positive:
        answer = ("Há divergência no catálogo: a regra informa entrada gratuita, mas também há preço "
                  "de entrada positivo cadastrado. Confirme a condição de entrada na fonte cadastrada.")
        if low is not None:
            answer += f" Preço mínimo cadastrado: {money(low)}."
        if high is not None:
            answer += f" Preço máximo cadastrado: {money(high)}."
    elif field != "preco_entrada":
        value = getattr(tour, field)
        label = "mínimo" if field == "preco_minimo" else "máximo"
        answer = "Entrada gratuita, conforme a regra de preço cadastrada. " if free else ""
        answer += (f"Preço {label} de entrada por pessoa: {money(value)}." if value is not None else
                   f"O preço {label} numérico não está informado no catálogo do BSBora.")
    elif free:
        answer = "Entrada gratuita, conforme a regra de preço cadastrada."
    elif rule and (low is None or high is None or low == high == 0):
        # A regra pode informar valor, pagamento, isenções, agendamento ou horários.
        # Reproduzi-la evita afirmar falta de informação que existe no próprio texto
        # e evita transformar gratuidade parcial em gratuidade para todos.
        answer = "As condições de entrada são as descritas na regra de preço cadastrada."
    elif low is not None and high is not None:
        answer = ("Entrada gratuita (R$ 0,00)." if low == high == 0 else
                  f"Entrada cadastrada por pessoa: {money(low)}." if low == high else
                  f"Entrada cadastrada por pessoa: de {money(low)} a {money(high)}.")
    else:
        answer = "O preço completo de entrada não está confirmado no catálogo do BSBora."
        if low is not None:
            answer += f" Preço mínimo cadastrado: {money(low)}."
        if high is not None:
            answer += f" Preço máximo cadastrado: {money(high)}."
    if rule:
        answer += f" Regras de preço: {rule}"
    return answer


def render_field(tour: Tour, field: str) -> str:
    """Campos desconhecidos permanecem desconhecidos, inclusive preço e booleanos."""
    if field in {"preco_entrada", "preco_minimo", "preco_maximo"}:
        return render_price(tour, field)
    if field == "duracao_estimada_minutos":
        duration = tour.duracao_estimada_minutos
        return (f"Duração estimada cadastrada: {duration} minutos." if duration is not None and duration > 0 else
                "A duração estimada da visita não está informada no catálogo do BSBora.")
    if field == "adequado_criancas":
        return {True: "O catálogo confirma a adequação para crianças.",
                False: "O catálogo registra que o local não é adequado para crianças.",
                None: "A adequação para crianças não está confirmada no catálogo do BSBora."}[tour.adequado_criancas]
    label = {"horarios": "Horários cadastrados", "endereco": "Endereço cadastrado",
             "acessibilidade": "Acessibilidade cadastrada", "fonte_url": "Fonte cadastrada"}[field]
    value = getattr(tour, field)
    return f"{label}: {value}" if value else f"{label}: informação não disponível no catálogo do BSBora."


def factual_answer(question: str, selection: PlaceSelection) -> str | None:
    """Retorna None quando não há identidade e intenção suficientes para validar.

    Recomendações e pedidos narrativos continuam sob avaliação do modelo. Não
    substituímos uma solicitação mais ampla por uma listagem parcial de campos.
    """
    if selection.status == "ambiguous":
        names = "; ".join(dict.fromkeys(f"{tour.nome} ({tour.codigo})" for tour in selection.tours))
        return f"Encontrei mais de um local para esse nome: {names}. Qual deles você deseja consultar?"
    if selection.status != "named":
        return None
    query = normalized(question)
    if re.search(r"\b(recomend\w*|sugir\w*|sugest\w*|roteiro|procuro|quero|compare|comparar|"
                 r"historia|explique|descreva|reserve|agende|marque|como|por que|o que)\b", query):
        return None
    fields = requested_fields(question)
    if not fields or any(isinstance(tour, CinemaTour) for tour in selection.tours):
        return None
    blocks = []
    for tour in selection.tours:
        lines = [tour.nome, *[render_field(tour, field) for field in fields]]
        if "fonte_url" not in fields:
            lines.append(f"Fonte cadastrada: {tour.fonte_url}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)
