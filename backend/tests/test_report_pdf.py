from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

from backend import report_pdf
from backend.report_pdf import PdfGenerationError, create_report_pdf, find_pdf_browser


def test_detecta_edge_instalado_fora_do_path(tmp_path, monkeypatch):
    monkeypatch.setattr(report_pdf.shutil, "which", lambda name: None)
    monkeypatch.setattr(report_pdf.sys, "platform", "win32")
    for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        monkeypatch.setenv(variable, str(tmp_path))
    browser = tmp_path / "Microsoft/Edge/Application/msedge.exe"
    browser.parent.mkdir(parents=True)
    browser.touch()
    assert find_pdf_browser() == browser


def test_sem_navegador_informa_como_configurar(tmp_path, monkeypatch):
    monkeypatch.setattr(report_pdf.shutil, "which", lambda name: None)
    monkeypatch.setattr(report_pdf.sys, "platform", "win32")
    for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        monkeypatch.setenv(variable, str(tmp_path))
    with pytest.raises(PdfGenerationError, match="--pdf-browser"):
        find_pdf_browser()
    with pytest.raises(PdfGenerationError, match="Navegador não encontrado"):
        find_pdf_browser(tmp_path / "ausente.exe")


def test_pdf_expande_detalhes_preserva_json_e_nao_modifica_html(tmp_path, monkeypatch):
    folder = tmp_path / "consulta com espaço & símbolo"
    folder.mkdir()
    report = folder / "relatorio.html"
    original = '<meta charset="utf-8"><details><summary>Perfil</summary>Brasília</details><a href="registro.json">JSON</a>'
    report.write_text(original, encoding="utf-8")
    browser = tmp_path / "chrome.exe"
    browser.touch()
    temporary_folders = []

    def convert(command, **kwargs):
        generated = Path(next(arg.split("=", 1)[1] for arg in command if arg.startswith("--print-to-pdf=")))
        source = generated.with_suffix(".html")
        html = source.read_text(encoding="utf-8")
        assert '<details open>' in html and 'Brasília' in html
        assert report.with_name("registro.json").as_uri() in html
        assert command[-1] == source.as_uri()
        assert str(browser) == command[0]
        assert f"--user-data-dir={generated.parent / 'profile'}" in command
        assert kwargs["timeout"] == 60
        temporary_folders.append(generated.parent)
        generated.write_bytes(b"%PDF-1.7\nconteudo\n%%EOF")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(report_pdf.subprocess, "run", convert)
    pdf = create_report_pdf(report, browser)
    assert pdf == report.with_suffix(".pdf")
    assert pdf.read_bytes().startswith(b"%PDF-")
    assert report.read_text(encoding="utf-8") == original
    assert all(not folder.exists() for folder in temporary_folders)


@pytest.mark.parametrize("failure,expected", [
    ("timeout", "60 segundos"), ("exit", "código 2"),
    ("missing", "não criou"), ("invalid", "não é PDF"), ("os", "Não foi possível converter"),
])
def test_falha_na_conversao_preserva_html_json_e_pdf_anterior(tmp_path, monkeypatch, failure, expected):
    report = tmp_path / "relatorio.html"
    report.write_text('<details>Conteúdo</details>', encoding="utf-8")
    record = tmp_path / "registro.json"
    record.write_text('{}', encoding="utf-8")
    pdf = report.with_suffix(".pdf")
    pdf.write_bytes(b"PDF anterior")
    browser = tmp_path / "chrome.exe"
    browser.touch()

    def fail(command, **kwargs):
        if failure == "timeout":
            raise subprocess.TimeoutExpired(command, 60)
        if failure == "os":
            raise OSError("Sem permissão")
        if failure == "invalid":
            generated = Path(next(arg.split("=", 1)[1] for arg in command if arg.startswith("--print-to-pdf=")))
            generated.write_bytes(b"HTML em vez de PDF")
        return SimpleNamespace(returncode=2 if failure == "exit" else 0)

    monkeypatch.setattr(report_pdf.subprocess, "run", fail)
    with pytest.raises(PdfGenerationError, match=expected):
        create_report_pdf(report, browser)
    assert report.exists() and record.read_text(encoding="utf-8") == '{}'
    assert pdf.read_bytes() == b"PDF anterior"
