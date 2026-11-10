"""Demonstração local: python -m backend.demo_rag ["pergunta"] [--no-open]."""

import argparse
import asyncio
from dataclasses import asdict
from datetime import datetime
from html import escape
import json
from pathlib import Path
import sys
from time import perf_counter
from urllib.parse import urlsplit
import uuid
import webbrowser
from zoneinfo import ZoneInfo

import httpx

from .assistant import ReplyTrace, reply
from .config import ROOT, Settings
from .contracts import ChatRequest, today_local
from .errors import AssistantError
from .report_pdf import PdfGenerationError, create_report_pdf

DEFAULT_OUTPUT = ROOT / "documentos/semana-2/Entrega/evidencias/demonstracoes"


def source_link(value: str | None) -> str:
    """Fontes vêm do catálogo; nunca permitir links executáveis no relatório."""
    value = value or ""
    try:
        parsed = urlsplit(value)
        allowed = parsed.scheme in {"https", "http"} and bool(parsed.netloc) and not parsed.username
    except ValueError:
        allowed = False
    if not allowed:
        return escape(value) if value else "Fonte não informada."
    return f'<a href="{escape(value, quote=True)}" target="_blank" rel="noopener noreferrer">{escape(value)}</a>'


def as_json(value) -> str:
    return escape(json.dumps(value, ensure_ascii=False, indent=2))


def render_report(record: dict) -> str:
    request = record["request"]
    retrieval = record["trace"]["retrieval"]
    matches = retrieval["matches"] if retrieval else []
    sent = {row["codigo"]: row for row in record["trace"]["model_catalog"]}
    cards, sources = [], []
    for rank, match in enumerate(matches, 1):
        meta = match["metadata"]
        score = (f'Similaridade: {match["similarity"]:.4f}' if match["similarity"] is not None
                 else f'Pontuação textual: {match.get("text_score", 0)}')
        supplied = match["codigo"] in sent
        sent_detail = (f'<details><summary>Campos exatos fornecidos ao modelo</summary><pre>{as_json(sent[match["codigo"]])}</pre></details>'
                       if supplied else '<p class="note">Este documento não foi enviado ao modelo nesta chamada.</p>')
        cards.append(f'''<article class="document" id="doc-{rank}">
<div class="eyebrow">RESULTADO {rank} · {escape(score)}</div>
<h3>{escape(match["title"])}</h3><p class="identifier">{escape(match["document_id"])}</p>
<pre>{escape(match["content"])}</pre>{sent_detail}
<p>Fonte do registro: {source_link(meta.get("fonte_url"))}<br>Data cadastrada de verificação: {escape(str(meta.get("verificado_em", "Não informada")))}</p>
</article>''')
        if supplied:
            sources.append(f'''<li><a href="#doc-{rank}">{escape(match["codigo"])} · {escape(match["title"])}</a>
<div>{source_link(meta.get("fonte_url"))}</div><small>Documento: {escape(match["document_id"])}</small></li>''')
    answer = record["response"]
    if answer is not None:
        answer_html = f'<div class="answer">{escape(answer["message"])}</div>'
        if (answer.get("itinerary") or answer.get("place_references") or answer.get("cinema_references")
                or answer.get("calendar_dates") or answer.get("warnings")):
            answer_html += f'<details><summary>Roteiro, datas, referências e avisos retornados</summary><pre>{as_json(answer)}</pre></details>'
    else:
        answer_html = f'<div class="error">Falha registrada: {escape(record["error"]["message"])}</div>'
    retrieval_note = (f'Método: {escape(retrieval["retrieval_method"])} · Status: {escape(retrieval["status"])} · '
                      f'Limite: {retrieval["match_count"]} · Limiar: {retrieval["min_similarity"]}'
                      if retrieval else "A chamada não chegou a produzir um resultado de recuperação.")
    source_html = ('<ol class="sources">' + "".join(sources) + '</ol>' if sources else
                   '<p>Nenhuma fonte foi enviada ao modelo nesta chamada. Confira o status e a resposta acima.</p>')
    return f'''<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>BSBora · Demonstração do RAG</title><style>
:root{{font-family:Segoe UI,Arial,sans-serif;color:#17324d;background:#f1f5f8;line-height:1.6}}
*{{box-sizing:border-box}}body{{margin:0}}main{{max-width:1100px;margin:0 auto;padding:42px 24px 70px}}
header{{background:#14364b;color:white;border-radius:18px;padding:30px 34px;margin-bottom:24px}}
header p{{color:#d2e5ed;margin:8px 0}}h1{{font-size:32px;line-height:1.2;margin:8px 0 16px}}h2{{font-size:23px;margin:0 0 18px}}h3{{margin:8px 0;font-size:19px}}
section{{background:white;border:1px solid #dce5eb;border-radius:15px;padding:26px 30px;margin:20px 0}}
blockquote{{margin:0;font-size:23px;border-left:4px solid #19858a;padding:10px 20px;background:#edf7f6}}
.document{{border-top:1px solid #dbe6ea;padding:24px 0 12px}}.document:first-of-type{{border-top:0}}
.eyebrow{{font-size:12px;font-weight:700;letter-spacing:1px;color:#237078}}.identifier,small,.note{{color:#526879}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#f4f7f9;padding:18px;border-radius:9px;font:14px/1.6 Consolas,monospace}}
.answer{{white-space:pre-wrap;font-size:18px;background:#edf7f1;border-left:4px solid #328360;padding:22px}}
a{{color:#096978;overflow-wrap:anywhere}}details{{margin:14px 0}}summary{{cursor:pointer;font-weight:600}}.sources li{{padding:10px 0}}
.error{{background:#fff0ec;color:#8c3525;padding:20px;border-radius:9px}}footer{{font-size:13px;color:#526879}}
@page{{size:A4;margin:14mm}}
@media print{{
html,body{{background:white;font-size:11px;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
main{{max-width:none;padding:0}}header{{padding:24px 28px;border-radius:14px}}
h1{{font-size:27px}}h2{{font-size:20px;break-after:avoid}}h3{{font-size:17px;break-after:avoid}}
section{{padding:18px 22px;margin:16px 0;border-radius:12px;break-inside:auto;box-decoration-break:clone;-webkit-box-decoration-break:clone}}
blockquote{{font-size:19px}}pre{{font-size:10px;line-height:1.45;padding:12px;margin:10px 0}}
details{{display:block;margin:10px 0}}details pre{{display:block}}
summary{{display:block;list-style:none;font-size:11px;margin:12px 0 6px;break-after:avoid}}
.document{{padding:12px 0 6px}}.document+.document{{break-before:page;border-top:0;padding-top:10px}}
section:nth-of-type(2),section:nth-of-type(3){{break-before:page}}
.answer{{font-size:16px;padding:18px}}.sources li{{padding:6px 0}}footer{{font-size:10px}}p{{margin:8px 0}}
}}
</style></head><body><main>
<header><div>BSBORA / ENTREGA SEMANA 2</div><h1>Demonstração do primeiro RAG</h1>
<p>{escape(record["created_at"])} · Modelo: {escape(record["configuration"]["chat_model"])}</p>
<p>Consulta → recuperação → resposta → fontes, registradas em uma única execução.</p></header>
<section><h2>1. Consulta submetida ao sistema</h2><blockquote>{escape(request["message"])}</blockquote>
<details><summary>Perfil e histórico desta consulta</summary><pre>{as_json(request)}</pre></details></section>
<section><h2>2. Documentos recuperados</h2><p class="note">{retrieval_note}</p>
{"".join(cards) if cards else '<p>Nenhum documento recuperado.</p>'}</section>
<section><h2>3. Resposta do sistema</h2>{answer_html}
<p class="note">Confira as afirmações com os documentos acima. O registro do contexto não é uma avaliação automática da correção da resposta.</p></section>
<section><h2>4. Fontes do conteúdo fornecido à resposta</h2>{source_html}
<p class="note">Esta lista identifica as fontes dos registros efetivamente enviados ao modelo. Não afirma que todas foram citadas ou utilizadas em cada frase. As fontes externas não foram reconsultadas por este comando.</p></section>
<footer>Tempo total: {record["elapsed_ms"] / 1000:.2f} s · Evidência completa: <a href="registro.json">registro.json</a>
<br>Guarde este relatório, seu PDF e o JSON para a entrega.</footer>
</main></body></html>'''


async def demonstrate(request: ChatRequest, settings: Settings, client: httpx.AsyncClient) -> dict:
    trace = ReplyTrace()
    started = perf_counter()
    response, error = None, None
    try:
        if settings.catalog_source != "supabase":
            raise AssistantError(503, "A demonstração da entrega exige CATALOG_SOURCE=supabase; o catálogo fictício não comprova fontes reais.")
        response = (await reply(request, settings, client, trace=trace)).model_dump(mode="json")
    except AssistantError as exc:
        error = {"status": exc.status, "message": exc.message}
    trace_data = asdict(trace)
    trace_data["retrieval"] = trace.retrieval.model_dump(mode="json") if trace.retrieval else None
    return {"created_at": datetime.now(ZoneInfo("America/Sao_Paulo")).isoformat(),
            "configuration": {"catalog_source": settings.catalog_source, "catalog_tables": list(settings.enabled_tables),
                              "chat_model": settings.ollama_model, "embedding_model": settings.ollama_embedding_model,
                              "match_count": settings.retrieval_match_count, "min_similarity": settings.retrieval_min_similarity},
            "request": request.model_dump(mode="json"), "trace": trace_data,
            "response": response, "error": error, "elapsed_ms": round((perf_counter() - started) * 1000, 2)}


def write_report(record: dict, output_root: Path) -> Path:
    # Pasta exclusiva: não substitui resultados anteriores, mesmo para a mesma pergunta.
    stamp = datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%Y%m%d-%H%M%S")
    folder = output_root / f"{stamp}-{uuid.uuid4().hex[:8]}"
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "registro.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report = folder / "relatorio.html"
    report.write_text(render_report(record), encoding="utf-8")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Digite uma pergunta e gere as quatro evidências da entrega em um relatório.")
    parser.add_argument("question", nargs="?", help="Pergunta entre aspas; sem argumento, o programa pergunta no terminal.")
    parser.add_argument("--request", type=Path, help="Opcional: JSON do contrato ChatRequest para perfil/histórico específicos.")
    parser.add_argument("--no-open", action="store_true", help="Gera os arquivos sem abrir o navegador.")
    parser.add_argument("--pdf-browser", type=Path, help="Executável do Chrome, Edge ou Chromium para gerar o PDF; detectado automaticamente por padrão.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    if args.question is not None and args.request is not None:
        parser.error("Use a pergunta ou --request, não ambos.")
    try:
        settings = Settings.from_env()
        if args.request:
            request = ChatRequest.model_validate_json(args.request.read_text(encoding="utf-8-sig"))
        else:
            question = args.question if args.question is not None else input("Digite a pergunta: ").strip()
            request = ChatRequest(message=question, history=[], catalog_source=settings.catalog_source,
                                  catalog_table=settings.catalog_table, catalog_tables=list(settings.enabled_tables),
                                  context={"month": today_local().strftime("%Y-%m"), "participants": 1,
                                           "available_centavos": 10000, "origin": "Plano Piloto",
                                           "children": False, "free_dates": []})
        print("Consultando a base e gerando a resposta. Aguarde o modelo local...", flush=True)

        async def run():
            async with httpx.AsyncClient(trust_env=False) as client:
                return await demonstrate(request, settings, client)

        record = asyncio.run(run())
        report = write_report(record, args.output_dir.resolve())
        print(f"\nRelatório: {report}\nEvidência: {report.parent / 'registro.json'}", flush=True)
        pdf_failed = False
        try:
            print("Gerando o PDF da demonstração...", flush=True)
            pdf = create_report_pdf(report, args.pdf_browser)
            print(f"PDF: {pdf}", flush=True)
        except PdfGenerationError as exc:
            pdf_failed = True
            print(f"Não foi possível gerar o PDF: {exc}\nO HTML e o JSON foram preservados em {report.parent}.", file=sys.stderr)
        if not args.no_open:
            webbrowser.open(report.as_uri())
        if record["error"]:
            print(f"Falha registrada no relatório: {record['error']['message']}", file=sys.stderr)
            return 1
        return 1 if pdf_failed else 0
    except (OSError, ValueError, EOFError) as exc:
        print(f"Não foi possível preparar a demonstração: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nDemonstração interrompida.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
