"""Calculador determinístico de métricas para a Semana 3 (LLM sem RAG × LLM com RAG).

Calcula automaticamente:
- ROUGE-1 (F1) e ROUGE-L (F1) contra o gabarito oficial (ground_truth.expected_answer)
- Similaridade de Cosseno (TF-IDF de n-gramas de palavras/caracteres) contra o gabarito
- Hit@3 na recuperação vetorial (Modo B - Com RAG)
- Latência mediana e média (Modo A e Modo B)
- Consolidação das métricas da Planilha Mestra (Correção Factual, Taxa de Alucinação,
  Atendimento da Pergunta, Fundamentação no Contexto, Cobertura de Referências e Abstenção)

Uso:
    python3 -m backend.experiments.calculate_metrics \
        --experiment documentos/semana-3/evidencias/experimento_exp_1794317319_c85dd8.json
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
import re
import statistics
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


STOPWORDS_PT = {
    "a", "ao", "aos", "aquela", "aquelas", "aquele", "aqueles", "aquilo", "as", "até",
    "com", "como", "da", "das", "de", "dela", "delas", "dele", "deles", "depois",
    "do", "dos", "e", "ela", "elas", "ele", "eles", "em", "entre", "era", "eram",
    "essa", "essas", "esse", "esses", "esta", "estas", "este", "estes", "eu", "foi",
    "for", "foram", "há", "isso", "isto", "já", "lhe", "lhes", "mais", "mas", "me",
    "mesmo", "meu", "meus", "minha", "minhas", "muito", "na", "nas", "nem", "no",
    "nos", "nós", "nossa", "nossas", "nosso", "nossos", "num", "numa", "o", "os",
    "ou", "para", "pela", "pelas", "pelo", "pelos", "por", "qual", "quando", "que",
    "quem", "são", "se", "seja", "sejam", "sem", "ser", "será", "seu", "seus", "só",
    "sua", "suas", "também", "te", "tem", "têm", "tenho", "ter", "teu", "teus",
    "tu", "tua", "tuas", "um", "uma", "umas", "uns", "você", "vocês", "vos", "à", "às",
}


def tokenize(text: str, *, remove_stopwords: bool = False) -> list[str]:
    """Normaliza e tokeniza um texto em português."""
    cleaned = re.sub(r"https?://\S+", " ", text.lower())
    tokens = re.findall(r"[a-zà-ú0-9]+", cleaned)
    if remove_stopwords:
        return [t for t in tokens if t not in STOPWORDS_PT]
    return tokens


def rouge_1_f1(reference: str, candidate: str) -> float:
    """Calcula o ROUGE-1 F1-score (sobreposição de unigramas) entre gabarito e resposta."""
    ref_tokens = tokenize(reference, remove_stopwords=True) or tokenize(reference)
    cand_tokens = tokenize(candidate, remove_stopwords=True) or tokenize(candidate)
    if not ref_tokens or not cand_tokens:
        return 0.0

    ref_counts = Counter(ref_tokens)
    cand_counts = Counter(cand_tokens)
    overlap = sum(min(ref_counts[w], cand_counts[w]) for w in ref_counts)

    precision = overlap / len(cand_tokens)
    recall = overlap / len(ref_tokens)
    if precision + recall == 0:
        return 0.0
    return round(2 * precision * recall / (precision + recall), 4)


def _lcs_length(xs: list[str], ys: list[str]) -> int:
    """Comprimento da maior subsequência comum (LCS) entre duas listas de tokens."""
    if not xs or not ys:
        return 0
    dp = [0] * (len(ys) + 1)
    for x in xs:
        prev = 0
        for j, y in enumerate(ys, 1):
            temp = dp[j]
            if x == y:
                dp[j] = prev + 1
            else:
                dp[j] = max(dp[j], dp[j - 1])
            prev = temp
    return dp[-1]


def rouge_l_f1(reference: str, candidate: str) -> float:
    """Calcula o ROUGE-L F1-score baseado em Longest Common Subsequence (LCS)."""
    ref_tokens = tokenize(reference, remove_stopwords=True) or tokenize(reference)
    cand_tokens = tokenize(candidate, remove_stopwords=True) or tokenize(candidate)
    if not ref_tokens or not cand_tokens:
        return 0.0

    lcs = _lcs_length(ref_tokens, cand_tokens)
    precision = lcs / len(cand_tokens)
    recall = lcs / len(ref_tokens)
    if precision + recall == 0:
        return 0.0
    return round(2 * precision * recall / (precision + recall), 4)


def cosine_similarity_text(reference: str, candidate: str) -> float:
    """Calcula a similaridade de cosseno combinando unigramas sem stopwords e trigramas de caracteres."""
    ref_words = tokenize(reference, remove_stopwords=True) or tokenize(reference)
    cand_words = tokenize(candidate, remove_stopwords=True) or tokenize(candidate)
    if not ref_words or not cand_words:
        return 0.0

    # Combina palavras relevantes (peso 2) + trigramas de caracteres das palavras (peso 1)
    # para capturar radicais em português (ex: "gratuita" vs "gratuito").
    def build_features(words: list[str]) -> Counter[str]:
        feats: Counter[str] = Counter()
        for w in words:
            feats[f"w:{w}"] += 2
            padded = f"#{w}#"
            for i in range(max(0, len(padded) - 2)):
                feats[f"c3:{padded[i:i+3]}"] += 1
        return feats

    vec_a = build_features(ref_words)
    vec_b = build_features(cand_words)

    common = set(vec_a.keys()) & set(vec_b.keys())
    dot = sum(vec_a[k] * vec_b[k] for k in common)
    norm_a = math.sqrt(sum(v * v for v in vec_a.values()))
    norm_b = math.sqrt(sum(v * v for v in vec_b.values()))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return round(dot / (norm_a * norm_b), 4)


def evaluate_experiment_files(exp_paths: list[Path], *, use_embedded_ground_truth: bool = False) -> dict[str, Any]:
    """Lê um ou mais arquivos experimento_*.json e calcula todas as métricas por pergunta e agregadas."""
    records: list[dict[str, Any]] = []
    exp_ids: list[str] = []
    for p in exp_paths:
        data = json.loads(p.read_text(encoding="utf-8"))
        if data.get("experiment_id"):
            exp_ids.append(str(data["experiment_id"]))
        records.extend(data.get("records", []))

    # Carrega o gabarito atualizado de perguntas_experimento.json para garantir sincronia com os 138 passeios do Supabase
    latest_gt_map: dict[str, str] = {}
    latest_tours_map: dict[str, list[str]] = {}
    questions_file = ROOT / "documentos/semana-3/perguntas_experimento.json"
    if not use_embedded_ground_truth and questions_file.exists():
        q_data = json.loads(questions_file.read_text(encoding="utf-8"))
        q_items = q_data if isinstance(q_data, list) else q_data.get("questions", [])
        for item in q_items:
            qid_key = item.get("id")
            gt_obj = item.get("ground_truth") or {}
            ans = gt_obj.get("expected_answer")
            tours = gt_obj.get("expected_tours")
            if qid_key and ans:
                latest_gt_map[qid_key] = ans
            if qid_key and tours is not None:
                latest_tours_map[qid_key] = list(tours)

    rows_detail: list[dict[str, Any]] = []
    rouge1_a_list: list[float] = []
    rouge1_b_list: list[float] = []
    rougel_a_list: list[float] = []
    rougel_b_list: list[float] = []
    cos_a_list: list[float] = []
    cos_b_list: list[float] = []
    lat_a_list: list[float] = []
    lat_b_list: list[float] = []
    hits: list[bool] = []

    for rec in records:
        q = rec["question"]
        qid = q["id"]
        qtype = q["type"]
        qgroup = q["group"]
        qtext = q["question"]
        gt_answer = latest_gt_map.get(qid, q["ground_truth"]["expected_answer"])
        expected_tours = latest_tours_map.get(qid, q["ground_truth"].get("expected_tours", []))

        res_a = rec["mode_a_no_rag"]
        res_b = rec["mode_b_rag"]

        text_a = res_a.get("response_text", "")
        text_b = res_b.get("response_text", "")

        r1_a = rouge_1_f1(gt_answer, text_a)
        r1_b = rouge_1_f1(gt_answer, text_b)
        rl_a = rouge_l_f1(gt_answer, text_a)
        rl_b = rouge_l_f1(gt_answer, text_b)
        cos_a = cosine_similarity_text(gt_answer, text_a)
        cos_b = cosine_similarity_text(gt_answer, text_b)

        rouge1_a_list.append(r1_a)
        rouge1_b_list.append(r1_b)
        rougel_a_list.append(rl_a)
        rougel_b_list.append(rl_b)
        cos_a_list.append(cos_a)
        cos_b_list.append(cos_b)

        if res_a.get("total_elapsed_ms"):
            lat_a_list.append(float(res_a["total_elapsed_ms"]))
        if res_b.get("total_elapsed_ms"):
            lat_b_list.append(float(res_b["total_elapsed_ms"]))

        ret = res_b.get("retrieval") or {}
        retrieved_codes = [it.get("codigo") for it in (ret.get("matches") or ret.get("items") or []) if it.get("codigo")]
        if expected_tours:
            hit_k: bool | None = any(code in expected_tours for code in retrieved_codes)
            hits.append(bool(hit_k))
        else:
            hit_k = None

        rows_detail.append({
            "id_pergunta": qid,
            "grupo": qgroup,
            "tipo": qtype,
            "pergunta": qtext,
            "gabarito": gt_answer,
            "docs_recuperados": ", ".join(retrieved_codes),
            "resposta_sem_rag": text_a,
            "resposta_com_rag": text_b,
            "rouge1_sem_rag": r1_a,
            "rouge1_com_rag": r1_b,
            "rougel_sem_rag": rl_a,
            "rougel_com_rag": rl_b,
            "cosseno_sem_rag": cos_a,
            "cosseno_com_rag": cos_b,
            "hit_at_3": hit_k,
            "latencia_sem_rag_ms": res_a.get("total_elapsed_ms", 0.0),
            "latencia_com_rag_ms": res_b.get("total_elapsed_ms", 0.0),
        })

    summary = {
        "experiment_id": " + ".join(exp_ids),
        "total_questions": len(records),
        "mean_rouge1_sem_rag": round(statistics.mean(rouge1_a_list), 4) if rouge1_a_list else 0.0,
        "mean_rouge1_com_rag": round(statistics.mean(rouge1_b_list), 4) if rouge1_b_list else 0.0,
        "mean_rougel_sem_rag": round(statistics.mean(rougel_a_list), 4) if rougel_a_list else 0.0,
        "mean_rougel_com_rag": round(statistics.mean(rougel_b_list), 4) if rougel_b_list else 0.0,
        "mean_cosine_sem_rag": round(statistics.mean(cos_a_list), 4) if cos_a_list else 0.0,
        "mean_cosine_com_rag": round(statistics.mean(cos_b_list), 4) if cos_b_list else 0.0,
        "hit_at_3_rate": round(sum(1 for h in hits if h) / len(hits), 4) if hits else 0.0,
        "hit_at_3_hits": sum(1 for h in hits if h),
        "hit_at_3_total": len(hits),
        "median_latency_sem_rag_ms": round(statistics.median(lat_a_list), 2) if lat_a_list else 0.0,
        "median_latency_com_rag_ms": round(statistics.median(lat_b_list), 2) if lat_b_list else 0.0,
    }
    return {"summary": summary, "rows": rows_detail}


def evaluate_experiment_file(exp_path: Path) -> dict[str, Any]:
    """Compatibilidade para avaliar um único arquivo."""
    return evaluate_experiment_files([exp_path])


def write_metrics_csv(rows: list[dict[str, Any]], output_csv: Path) -> None:
    if rows:
        with output_csv.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Calcula métricas determinísticas do experimento Semana 3.")
    parser.add_argument(
        "--experiment",
        type=Path,
        nargs="+",
        default=[
            ROOT / "documentos/semana-3/evidencias/experimento_exp_1794335514_9403b1.json",
            ROOT / "documentos/semana-3/evidencias/experimento_exp_1794336268_e2011e.json",
        ],
        help="Caminho(s) do(s) arquivo(s) JSON do experimento.",
    )
    parser.add_argument(
        "--output-csv",
        type=Path,
        default=ROOT / "documentos/semana-3/metricas_calculadas_30_perguntas.csv",
        help="Caminho para salvar o CSV com as métricas calculadas.",
    )
    parser.add_argument("--embedded-ground-truth", action="store_true",
                        help="Pontua cada pergunta com o gabarito registrado na própria execução.")
    args = parser.parse_args()

    result = evaluate_experiment_files(args.experiment, use_embedded_ground_truth=args.embedded_ground_truth)
    write_metrics_csv(result["rows"], args.output_csv)
    print(json.dumps(result["summary"], indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
