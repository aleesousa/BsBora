"""Confere recomendações arquivadas por orçamento e data, sem inferência generativa."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timedelta
from decimal import Decimal
import json
from pathlib import Path
import re

from backend.agents.planner.roteiros import _funcionamento
from backend.calendar_queries import resolve_dates
from backend.events_reconciler import parse_preco_reais
from backend.grounding import normalized
from backend.intent import extrair_criterios

from .auditar_fidelidade_rag import EXPERIMENTS, REPORT, WEEK3


WEEK3_CASES = {"AJU-05", "AJU-06", "FIN-07", "FIN-08", "FIN-09", "FIN-10", "FIN-12"}
WEEK7_CASES = {"S3-03", "EV-01", "EV-04", "CN-01", "CN-02"}
WEEK7 = REPORT.parents[1]
WEEK7_FILES = {
    "D": WEEK7 / "evidencia_avaliacao_chat_rag_deepseek.json",
    "Q": WEEK7 / "evidencia_avaliacao_chat_rag.json",
}


def budget_in_reais(question: str) -> Decimal | None:
    criteria = extrair_criterios(question)
    if criteria.gratuito:
        return Decimal(0)
    if criteria.preco_maximo_centavos is not None:
        return Decimal(criteria.preco_maximo_centavos) / 100
    return None


def requested_dates(question: str, anchor: date) -> list[date]:
    if "esta semana" in normalized(question) or "nesta semana" in normalized(question):
        monday = anchor - timedelta(days=anchor.weekday())
        return [monday + timedelta(days=offset) for offset in range(7)]
    return resolve_dates(question, anchor, anchor.strftime("%Y-%m"), strict=True)


def money_range(value: str) -> tuple[Decimal | None, Decimal | None]:
    if value in ("", "-"):
        return None, None
    open_upper = value.endswith("+")
    low_token, dash, high_token = value.removesuffix("+").partition("-")
    low = parse_preco_reais(low_token)
    high = parse_preco_reais(high_token) if dash else low
    if low is None or high is None or high < low or (dash and open_upper):
        raise ValueError(f"Faixa de preço inválida: {value}")
    return low, None if open_upper else high


def price_verdict(budget, declared, registered, role):
    """Um valor inicial compatível deixa o teto indeterminado."""
    if budget is None:
        return "nao_se_aplica"
    reported_min, reported_max = declared
    low, high = registered
    if role == "excluida":
        if high is not None and high <= budget:
            return "exclusao_incorreta"
        if low is not None and low > budget:
            return "exclusao_correta"
        return "indeterminado"
    if reported_min is not None and reported_min > budget:
        return "fora_do_teto"
    if low is not None and low > budget:
        return "fora_do_teto"
    if high is not None and high <= budget:
        return "compativel_no_catalogo"
    if low is None and high is None and reported_max is not None and reported_max <= budget:
        return "compativel_so_no_texto"
    return "indeterminado"


def date_verdict(window: list[date], reported: str) -> str:
    if not window:
        return "nao_se_aplica"
    if reported in ("", "-"):
        return "indeterminado"
    return "compativel_so_no_texto" if date.fromisoformat(reported) in window else "fora_da_janela"


def load_inputs(path: Path):
    options = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            key = row["semana"], row["pergunta"], row["modelo"], row["modo"]
            options[key].append(row)
    traces = {}
    for model, source in EXPERIMENTS.items():
        for row in json.loads(source.read_text(encoding="utf-8-sig"))["records"]:
            if row["question_id"] in WEEK3_CASES:
                for mode, outcome in (("sem_rag", row["mode_a_no_rag"]), ("rag", row["mode_b_rag"])):
                    traces["3", row["question_id"], model, mode] = (
                        row["question"]["question"], outcome["response_text"], None, outcome["retrieval"]
                    )
    for model, source in WEEK7_FILES.items():
        data = json.loads(source.read_text(encoding="utf-8-sig"))
        capture_date = datetime.fromisoformat(data["resumo"]["executado_em"]).date()
        for row in data["resultados"]:
            if row["id"] in WEEK7_CASES:
                answer = row["resposta"] if row["chat_status"] == 200 else None
                traces["7", row["id"], model, "rag"] = row["pergunta"], answer, capture_date, None
    if options.keys() - traces.keys():
        raise ValueError(f"Anotações sem execução correspondente: {options.keys() - traces.keys()}")
    catalog = {
        row["codigo"]: row
        for row in json.loads((WEEK3 / "experimento2-3b/catalogo_antes.json").read_text(encoding="utf-8-sig"))
    }
    return options, traces, catalog


def evaluate_option(row, budget, window, retrieval, catalog, snapshot):
    code = row["codigo"]
    registered = (None, None)
    archived = snapshot.get(code) if row["semana"] == "7" else None
    entry = archived if row["semana"] == "7" else catalog.get(code)
    if entry:
        registered = tuple(parse_preco_reais(entry[field]) for field in ("preco_minimo", "preco_maximo"))
    elif code != "-":
        raise ValueError(f"Registro de referência ausente: {code}")
    declared = money_range(row["preco"])
    options_omitted = []
    if row["papel"] == "unica":
        options_omitted = [
            item["codigo"] for item in retrieval["matches"]
            if item["codigo"] != code
            and catalog[item["codigo"]]["categoria"] == catalog[code]["categoria"]
            and (maximum := parse_preco_reais(catalog[item["codigo"]]["preco_maximo"])) is not None
            and maximum <= budget
        ]
    exact = declared[0] is not None and declared[0] == declared[1]
    fact_conflict = exact and registered[0] is not None and registered[0] == registered[1] and declared[0] != registered[0]
    calendar = date_verdict(window, row["data"])
    if archived and window:
        actual = date_verdict(window, archived["data"])
        if archived["data"] != row["data"]:
            calendar = "data_divergente_do_snapshot"
        elif actual == "compativel_so_no_texto":
            calendar = "compativel_no_snapshot"
    return {
        **row, "preco_catalogado": registered,
        "orcamento": price_verdict(budget, declared, registered, row["papel"]),
        "calendario": calendar,
        "data_confere_no_snapshot": archived["data"] == row["data"] if archived else None,
        "hora_confere_no_snapshot": archived["hora"] == row["hora"] if archived else None,
        "registro_snapshot": archived,
        "preco_declarado_divergente": fact_conflict,
        "outros_passeios_recuperados_na_categoria_dentro_do_teto": options_omitted,
    }


def schedule_check(catalog):
    """Confere com o cadastro a alegação 'todos os dias, 9h às 18h' de FIN-12."""
    schedule = catalog["PSS-045"]["horarios"]
    assertion = "Todos os dias, das 9h às 18h"
    slots = [[list(t) for t in _funcionamento(schedule, day)] for day in range(7)]
    stated = [[list(t) for t in _funcionamento(assertion, day)] for day in range(7)]
    different = [day for day in range(7) if slots[day] != stated[day]]
    return {"pergunta": "FIN-12", "modelo": "Q", "codigo": "PSS-045", "horario_cadastrado": schedule,
            "afirmacao": assertion, "dias_divergentes": different, "dia_base": "0=segunda",
            "resultado": "divergente" if different else "compativel"}


def evaluate(path: Path, snapshot_path: Path = REPORT / "referencias-calendario-semana-7.tsv") -> dict:
    options, traces, catalog = load_inputs(path)
    with snapshot_path.open(encoding="utf-8-sig", newline="") as handle:
        snapshot = {entry["codigo"]: entry for entry in csv.DictReader(handle, delimiter="\t")}
    outputs = []
    for (week, identifier, model, mode), (question, answer, anchor, retrieval) in traces.items():
        budget = budget_in_reais(question)
        days = requested_dates(question, anchor) if anchor else []
        if budget is None and not days:
            raise ValueError(f"Nenhuma restrição reconhecida: semana {week}/{identifier}.")
        candidates = options[week, identifier, model, mode]
        if candidates and not answer:
            raise ValueError(f"Recomendações anotadas sem resposta: {identifier}/{model}/{mode}")
        audited = [evaluate_option(row, budget, days, retrieval, catalog, snapshot) for row in candidates]
        outputs.append({
            "semana": week, "pergunta": identifier, "modelo": model, "modo": mode,
            "teto_reais": budget, "datas_pedidas": days,
            "cobertura": "sem_resposta" if answer is None else "opcoes" if audited else "sem_opcao_anotada",
            "opcoes": audited,
        })
    totals = Counter(item["cobertura"] for item in outputs)
    return {"cobertura": totals, "respostas": outputs, "horario_recorrente": schedule_check(catalog)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recomendacoes", type=Path, default=REPORT / "recomendacoes-restricoes.tsv")
    parser.add_argument("--snapshot", type=Path, default=REPORT / "referencias-calendario-semana-7.tsv")
    parser.add_argument("--saida", type=Path, required=True)
    args = parser.parse_args()
    data = evaluate(args.recomendacoes, args.snapshot)
    args.saida.write_text(json.dumps(data, default=str, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(data["cobertura"], ensure_ascii=False))


if __name__ == "__main__":
    main()
