"""Repete a geração da Semana 3 com os prompts e o catálogo congelados do E6."""

import argparse
import asyncio
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import time
from uuid import uuid4

import httpx

from backend.config import ROOT, Settings
from backend.contracts import parse_tour
from backend.deepseek import deepseek_content
from backend.errors import AssistantError
from backend.experiments.calculate_metrics import evaluate_experiment_files, write_metrics_csv
from backend.experiments.contracts import ExperimentReport, ModeResult, experiment_timestamp
from backend.experiments.run_comparison import (
    build_comparison_record, summarize_records, write_csv_rows, write_report,
)
from backend.grounding import GROUNDING_VERSION, factual_answer, select_places


WEEK3 = ROOT / "documentos" / "semana-3"
REFERENCE = WEEK3 / "experimento2-3b" / "experimento_exp_1794493372_18c66b.json"
CATALOG = REFERENCE.with_name("catalogo_antes.json")
DEFAULT_OUTPUT = WEEK3 / "experimento-deepseek"
MAX_TOKENS = 1024
TEMPERATURE = 0


async def generate(
    client: httpx.AsyncClient, settings: Settings, reference: ModeResult, catalog_answer: str | None = None,
) -> ModeResult:
    started = time.perf_counter()
    result = ModeResult(
        mode=reference.mode, prompt_messages=reference.prompt_messages,
        retrieval=reference.retrieval, grounding=reference.grounding,
    )
    try:
        text = await deepseek_content(
            client, settings, result.prompt_messages, max_tokens=MAX_TOKENS,
            usage={}, response_format="text", temperature=TEMPERATURE,
        )
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Resposta vazia ou inválida da DeepSeek.")
        result.response_text = catalog_answer or text.strip()
        if result.grounding is not None:
            result.raw_response_text = text.strip()
            result.grounding = {**result.grounding, "response_changed": result.response_text != result.raw_response_text}
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
        result.status = "error"
        result.error_message = str(exc)
        if result.grounding is not None:
            result.grounding = {**result.grounding, "action": "not_applied", "response_changed": False}
    result.total_elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    result.model_elapsed_ms = result.total_elapsed_ms
    return result


def catalog_answers(reference: ExperimentReport, catalog: list[dict]) -> dict[str, str | None]:
    if reference.configuration["grounding_version"] != GROUNDING_VERSION:
        raise ValueError("A versão da política de fundamentação diverge da rodada E6.")
    tours = {row["codigo"]: parse_tour(row) for row in catalog}
    answers = {}
    for record in reference.records:
        rag = record.mode_b_rag
        if rag.retrieval is None or rag.grounding is None:
            raise ValueError(f"Evidência de recuperação ausente no E6 em {record.question_id}.")
        question = record.question.question
        selection = select_places(question, [tours[match.codigo] for match in rag.retrieval.matches])
        answer = factual_answer(question, selection)
        expected_replacement = rag.grounding["action"] in {"catalog_fields", "clarification"}
        if (selection.codes != rag.grounding["selected_codes"]
                or selection.status != rag.grounding["selection_status"]
                or (answer is not None) != expected_replacement
                or (answer is not None and answer != rag.response_text)):
            raise ValueError(f"Fundamentação divergente do E6 em {record.question_id}.")
        answers[record.question_id] = answer
    return answers


async def run(output_dir: Path) -> int:
    settings = replace(Settings.from_env(), chat_provider="deepseek")
    settings.validate()
    reference_bytes = REFERENCE.read_bytes()
    catalog_bytes = CATALOG.read_bytes()
    reference = ExperimentReport.model_validate_json(reference_bytes)
    answers = catalog_answers(reference, json.loads(catalog_bytes))
    records = []
    async with httpx.AsyncClient() as client:
        for index, original in enumerate(reference.records, 1):
            no_rag = original.mode_a_no_rag
            rag = original.mode_b_rag
            catalog_answer = answers[original.question_id]
            if index % 2:
                no_rag = await generate(client, settings, no_rag)
                rag = await generate(client, settings, rag, catalog_answer)
            else:
                rag = await generate(client, settings, rag, catalog_answer)
                no_rag = await generate(client, settings, no_rag)
            records.append(build_comparison_record(original.question, no_rag, rag))
            print(f"[{index}/{len(reference.records)}] {original.question_id} | "
                  f"sem RAG: {no_rag.status} | com RAG: {rag.status}", flush=True)

    summary = summarize_records(records)
    report = ExperimentReport(
        experiment_id=f"exp_{int(time.time())}_{uuid4().hex[:6]}",
        created_at=experiment_timestamp(),
        configuration={
            **{key: value for key, value in reference.configuration.items() if key != "ollama_num_ctx"},
            "provider": settings.chat_provider,
            "model": settings.deepseek_model,
            "temperature": TEMPERATURE,
            "max_tokens": MAX_TOKENS,
            "thinking": "disabled",
            "response_format": "text",
            "retrieval_replay": True,
            "reference_experiment_id": reference.experiment_id,
            "reference_sha256": sha256(reference_bytes).hexdigest(),
            "catalog_sha256": sha256(catalog_bytes).hexdigest(),
        },
        summary=summary,
        records=records,
    )
    destination = output_dir / report.experiment_id
    destination.mkdir(parents=True, exist_ok=False)
    experiment_path = write_report(report, destination)
    write_csv_rows(records, destination / "avaliacao.csv")
    metrics = evaluate_experiment_files([experiment_path], use_embedded_ground_truth=True)
    write_metrics_csv(metrics["rows"], destination / "metricas.csv")
    (destination / "resumo_metricas.json").write_text(
        json.dumps(metrics["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    return int(bool(summary["mode_a_errors"] or summary["mode_b_errors"]))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    try:
        return asyncio.run(run(args.output_dir))
    except (AssistantError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
