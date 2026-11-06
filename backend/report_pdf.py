"""Conversão local de relatórios HTML usando um navegador Chromium instalado."""

from html import escape
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


class PdfGenerationError(RuntimeError):
    """A evidência HTML existe, mas sua conversão para PDF falhou."""


def find_pdf_browser(browser_path: Path | None = None) -> Path:
    if browser_path is not None:
        browser_path = browser_path.expanduser().resolve()
        if browser_path.is_file():
            return browser_path
        raise PdfGenerationError(f"Navegador não encontrado: {browser_path}")

    for name in ("chrome", "msedge", "chromium", "chromium-browser", "google-chrome"):
        executable = shutil.which(name)
        if executable:
            return Path(executable)

    candidates = []
    if sys.platform == "win32":
        for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            root = os.environ.get(variable)
            if root:
                candidates.extend(Path(root) / relative for relative in (
                    "Google/Chrome/Application/chrome.exe",
                    "Microsoft/Edge/Application/msedge.exe",
                    "Chromium/Application/chrome.exe",
                ))
    elif sys.platform == "darwin":
        for root in (Path("/Applications"), Path.home() / "Applications"):
            candidates.extend(root / relative for relative in (
                "Google Chrome.app/Contents/MacOS/Google Chrome",
                "Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                "Chromium.app/Contents/MacOS/Chromium",
            ))
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise PdfGenerationError(
        "Instale Google Chrome, Microsoft Edge ou Chromium para gerar o PDF, "
        "ou informe o executável com --pdf-browser."
    )


def create_report_pdf(report: Path, browser_path: Path | None = None) -> Path:
    """Salva relatorio.pdf ao lado do HTML, incluindo todos os detalhes recolhíveis.

    Não acessa o modelo nem o banco. Usa um perfil temporário de navegador e só
    substitui o PDF de destino depois de uma conversão bem-sucedida.
    """
    report = report.resolve()
    browser = find_pdf_browser(browser_path)
    destination = report.with_suffix(".pdf")
    try:
        html = report.read_text(encoding="utf-8").replace("<details>", "<details open>")
        # A cópia de impressão fica em outra pasta; preserve o destino do JSON.
        json_uri = escape(report.with_name("registro.json").as_uri(), quote=True)
        html = html.replace('href="registro.json"', f'href="{json_uri}"')
        with TemporaryDirectory(prefix="bsbora-pdf-", ignore_cleanup_errors=True) as temporary:
            folder = Path(temporary)
            source = folder / "relatorio.html"
            generated = folder / "relatorio.pdf"
            source.write_text(html, encoding="utf-8")
            result = subprocess.run(
                [str(browser), "--headless", "--disable-gpu", "--no-first-run",
                 "--no-default-browser-check", "--no-pdf-header-footer",
                 f"--user-data-dir={folder / 'profile'}",
                 f"--print-to-pdf={generated}", source.as_uri()],
                capture_output=True, timeout=60, check=False,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            )
            if result.returncode != 0:
                raise PdfGenerationError(f"O navegador encerrou a conversão com código {result.returncode}.")
            if not generated.is_file():
                raise PdfGenerationError("O navegador não criou o arquivo PDF.")
            with generated.open("rb") as stream:
                if stream.read(5) != b"%PDF-":
                    raise PdfGenerationError("O navegador gerou um arquivo que não é PDF.")
            shutil.copyfile(generated, destination)
    except subprocess.TimeoutExpired as exc:
        raise PdfGenerationError("O navegador excedeu o limite de 60 segundos para gerar o PDF.") from exc
    except OSError as exc:
        raise PdfGenerationError(f"Não foi possível converter o relatório para PDF: {exc}") from exc
    return destination
