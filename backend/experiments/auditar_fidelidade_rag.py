"""Avalia afirmações anotadas contra os trechos exatos de uma execução de RAG."""

import argparse
from collections import Counter
import csv
from dataclasses import asdict, dataclass
import json
from pathlib import Path

from .calculate_metrics import ROOT


MODEL = "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7"
REVISION = "b5113eb38ab63efdd7f280f8c144ea8b13f978ce"
CONFIDENCE = 0.80
REPORT = ROOT / "documentos/semana-7/avaliacao de modelos/deepseek"
WEEK3 = ROOT / "documentos/semana-3"
EXPERIMENTS = {
    "D": WEEK3 / "experimento-deepseek/exp_1797014394_babd49/experimento_exp_1797014394_babd49.json",
    "Q": WEEK3 / "experimento2-3b/experimento_exp_1794493372_18c66b.json",
}


@dataclass(frozen=True)
class Claim:
    modelo: str
    pergunta: str
    codigo: str
    campo: str
    afirmacao: str
    trecho: str | None


def load_claims(path: Path) -> list[Claim]:
    traces = {
        model: {row["question_id"]: row["mode_b_rag"] for row in
                json.loads(source.read_text(encoding="utf-8-sig"))["records"]}
        for model, source in EXPERIMENTS.items()
    }
    claims = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            for model in row["modelos"]:
                trace = traces[model][row["pergunta"]]
                if trace["status"] != "ok" or not trace["response_text"].strip():
                    raise ValueError(f"Resposta final ausente em {model}/{row['pergunta']}.")
                code = row["codigo"]
                value = row["valor"]
                passage = None
                if code != "-":
                    match, = [item for item in trace["retrieval"]["matches"] if item["codigo"] == code]
                    passage = match["supplied_text"]
                    if not passage or not any(passage in message["content"] for message in trace["prompt_messages"]):
                        raise ValueError(f"Trecho não enviado em {model}/{row['pergunta']}/{code}.")
                    value = f"{match['title']}: {value}."
                claims.append(Claim(model, row["pergunta"], code, row["campo"], value, passage))
    if len(set(claims)) != len(claims):
        raise ValueError("A anotação contém afirmações duplicadas.")
    return claims


def controls() -> list[Claim]:
    location = "Museu de Teste"
    premise = f"{location}: entrada gratuita. Abre de terça a domingo, das 09:00 às 18:00. Endereço: Rua Sul, nº 12."
    hypotheses = [
        ("preco", "a entrada é gratuita", "entailment"),
        ("preco", "a entrada custa R$ 50,00", "contradiction"),
        ("preco", "o estacionamento custa R$ 15,00", "neutral"),
        ("horario", "abre aos domingos às 09:00", "entailment"),
        ("horario", "abre às segundas-feiras às 09:00", "contradiction"),
        ("horario", "tem visitas noturnas guiadas na Lua Cheia", "neutral"),
        ("endereco", "o endereço é Rua Sul, nº 12", "entailment"),
        ("endereco", "o endereço é Rua Norte, nº 120", "contradiction"),
        ("endereco", "há um ponto de ônibus ao lado da entrada", "neutral"),
    ]
    return [Claim("controle", label, "-", field, f"{location}: {text}.", premise)
            for field, text, label in hypotheses]


def infer(claims: list[Claim], local_model: Path | None):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    torch.set_num_threads(min(6, torch.get_num_threads()))
    source = str(local_model) if local_model else MODEL
    options = {"local_files_only": True} if local_model else {"revision": REVISION}
    if local_model and (local_model / "revision.txt").read_text(encoding="ascii").strip() != REVISION:
        raise ValueError("A revisão do modelo local diverge da revisão do experimento.")
    tokenizer = AutoTokenizer.from_pretrained(source, **options)
    model = AutoModelForSequenceClassification.from_pretrained(source, **options).eval()
    labels = [model.config.id2label[i] for i in range(model.config.num_labels)]
    if set(labels) != {"entailment", "neutral", "contradiction"}:
        raise ValueError(f"Rótulos NLI inesperados: {labels}")
    scores = {}
    pairs = list(dict.fromkeys((c.trecho, c.afirmacao) for c in claims if c.trecho))
    with torch.inference_mode():
        for start in range(0, len(pairs), 8):
            batch = pairs[start:start + 8]
            premises, hypotheses = zip(*batch, strict=True)
            encoded = tokenizer(list(premises), list(hypotheses), padding=True, truncation=False, return_tensors="pt")
            if encoded["input_ids"].shape[1] > min(model.config.max_position_embeddings, tokenizer.model_max_length):
                raise ValueError("O par excede o contexto do NLI.")
            probabilities = model(**encoded).logits.softmax(dim=1).tolist()
            scores.update((pair, dict(zip(labels, values, strict=True)))
                          for pair, values in zip(batch, probabilities, strict=True))
    return scores


def explain(claim: Claim, scores: dict) -> dict:
    probs = scores.get((claim.trecho, claim.afirmacao))
    verdict = "sem_trecho"
    label = None
    if probs:
        label = max(probs, key=probs.get)
        verdict = label if probs[label] >= CONFIDENCE else "inconclusivo"
    return {**asdict(claim), "rotulo_nli": label, "veredito": verdict, "probabilidades": probs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--afirmacoes", type=Path, default=REPORT / "afirmacoes-fidelidade.tsv")
    parser.add_argument("--modelo-local", type=Path)
    parser.add_argument("--saida", type=Path, required=True)
    args = parser.parse_args()
    claims = load_claims(args.afirmacoes)
    probes = controls()
    print(f"Avaliando {len(claims)} afirmações registradas e {len(probes)} controles.", flush=True)
    scores = infer(claims + probes, args.modelo_local)
    results = [explain(c, scores) for c in claims]
    summary = {model: dict(Counter(r["veredito"] for r in results if r["modelo"] == model))
               for model in EXPERIMENTS}
    output = {
        "modelo": MODEL, "revisao": REVISION, "limiar": CONFIDENCE, "resumo": summary,
        "afirmacoes": results, "controles": [explain(c, scores) for c in probes],
    }
    args.saida.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
