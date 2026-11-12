"""Repete as 30 perguntas com novos parâmetros e calcula métricas em uma pasta nova."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

from backend.grounding import RAG_POLICIES


ROOT = Path(__file__).resolve().parents[2]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k", type=int, default=5, help="Máximo de documentos recuperados (padrão: 5).")
    parser.add_argument("--threshold", type=float, default=0.5, help="Limiar de similaridade (padrão: 0.5).")
    parser.add_argument("--mock", action="store_true", help="Validação simulada do fluxo; não mede qualidade do RAG.")
    parser.add_argument("--rag-policy", choices=RAG_POLICIES, default="validated")
    args = parser.parse_args(argv)
    if not 1 <= args.k <= 10 or not -1 <= args.threshold <= 1:
        parser.error("Use K entre 1 e 10 e limiar entre -1 e 1.")

    # Pasta exclusiva por execução: preserva todas as evidências anteriores.
    output = ROOT / "resultados" / f"rag-k{args.k}-{uuid4().hex}"
    output.mkdir(parents=True, exist_ok=False)
    command = [
        sys.executable, "-X", "utf8", "-m", "backend.experiments.run_comparison", "--all",
        "--k", str(args.k), "--threshold", str(args.threshold),
        "--rag-policy", args.rag_policy,
        "--output-dir", str(output), "--csv-file", str(output / "avaliacao.csv"),
    ]
    if args.mock:
        command.append("--mock")
    print(f"Resultados desta execução: {output}", flush=True)
    run = subprocess.run(command, cwd=ROOT)
    if run.returncode:
        return run.returncode

    experiments = list(output.glob("experimento_*.json"))
    if len(experiments) != 1:
        print("Não foi encontrado um único registro da execução.", file=sys.stderr)
        return 1
    metrics = subprocess.run([
        sys.executable, "-X", "utf8", "-m", "backend.experiments.calculate_metrics",
        "--experiment", str(experiments[0]), "--output-csv", str(output / "metricas.csv"),
    ], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if metrics.returncode:
        print(metrics.stderr, file=sys.stderr)
        return metrics.returncode
    (output / "resumo_metricas.json").write_text(metrics.stdout, encoding="utf-8")
    print(metrics.stdout)

    report = json.loads(experiments[0].read_text(encoding="utf-8"))
    records = report["records"]
    errors = sum(record[mode]["status"] == "error" for record in records
                 for mode in ("mode_a_no_rag", "mode_b_rag"))
    print(f"Perguntas registradas: {len(records)}. Resultados com erro: {errors}.")
    print("Os campos hit_at_3 dos arquivos existentes representam Hit@K nesta execução.")
    print(f"Evidências, planilha e métricas: {output}")
    if args.mock:
        print("SIMULAÇÃO: estes resultados servem apenas para verificar o fluxo.")
    return 1 if errors or len(records) != 30 else 0


if __name__ == "__main__":
    raise SystemExit(main())
