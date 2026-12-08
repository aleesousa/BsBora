"""Testes unitários para o Coletor do CCBB Brasília (dados/scraper/ccbb_eventos.py)."""

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
import pytest

from dados.scraper import ccbb_eventos
from dados.scraper.ccbb_eventos import (
    CCBB_LAT,
    CCBB_LON,
    CCBB_RA,
    COLUNAS_EVENTOS,
    _FALLBACK_CCBB_EVENTS,
    coletar_eventos_ccbb_com_metricas,
    extrair_eventos_html_ccbb,
    inferir_categoria_ccbb,
    normalizar_evento_ccbb,
    salvar_csv_ccbb,
    salvar_json_ccbb,
    salvar_metricas_ccbb,
    sincronizar_supabase_ccbb,
)


@pytest.fixture
def ccbb_offline(monkeypatch):
    class RelogioFixo(datetime):
        @classmethod
        def now(cls, tz=None):
            # 07/12 em UTC ainda é 06/12 em Brasília.
            return cls(2026, 12, 7, 1, tzinfo=timezone.utc).astimezone(tz)

    def rede_indisponivel(*args, **kwargs):
        raise httpx.ConnectError("CCBB indisponível no teste")

    monkeypatch.setattr(ccbb_eventos, "datetime", RelogioFixo)
    monkeypatch.setattr(ccbb_eventos.httpx, "Client", rede_indisponivel)
    monkeypatch.setattr(
        ccbb_eventos,
        "_FALLBACK_CCBB_EVENTS",
        [
            {
                "id": slug,
                "name": f"Exposição de teste: {slug}",
                "category": "Exposições e Artes Visuais",
                "start_date": "2026-12-01T09:00:00-03:00",
                "end_date": f"2026-12-{dia}T21:00:00-03:00",
                "is_free": True,
                "url": f"https://ccbb.com.br/brasilia/programacao/{slug}/",
            }
            for slug, dia in (("vence-ontem", "05"), ("vence-hoje", "06"), ("vence-amanha", "07"))
        ],
    )


def test_inferir_categoria_ccbb():
    assert inferir_categoria_ccbb("Festival de Cinema Italiano", "https://ccbb/cinema") == "Cinema e Audiovisual"
    assert inferir_categoria_ccbb("Espetáculo Teatral Locomotiva", "https://ccbb/teatro") == "Teatro e Artes Cênicas"
    assert inferir_categoria_ccbb("Mostra Musical Se Rasgum", "https://ccbb/musica") == "Música e Shows"
    assert inferir_categoria_ccbb("Oficina de Arte Infantil Educativo", "https://ccbb/educativo") == "Infantil e Oficinas"
    assert inferir_categoria_ccbb("Vik Muniz A Olho Nu", "https://ccbb/vik-muniz") == "Exposições e Artes Visuais"


def test_normalizar_evento_ccbb_completo():
    raw = _FALLBACK_CCBB_EVENTS[0]  # Vik Muniz
    ev = normalizar_evento_ccbb(raw, agora="2026-11-19T08:00:00")
    assert ev is not None
    assert ev["id_evento"] == "CCB-vik-muniz-a-olho-nu"
    assert ev["fonte"] == "ccbb_brasilia"
    assert "Vik Muniz" in ev["nome_evento"]
    assert ev["regiao_administrativa"] == CCBB_RA
    assert ev["latitude"] == CCBB_LAT
    assert ev["longitude"] == CCBB_LON
    assert ev["gratuito"] is True
    assert ev["preco_minimo"] == 0.0
    assert ev["publicado"] is True
    assert len(ev["hash_conteudo"]) == 16
    for col in COLUNAS_EVENTOS:
        assert col in ev


def test_extrair_eventos_html_ccbb():
    html_sample = """
    <html>
      <article class="card-programacao">
        <span class="categoria">Cinema</span>
        <h3>Mostra de Cinema Clássico</h3>
        <a href="https://ccbb.com.br/brasilia/cinema-classico/">Ver mais</a>
        <img src="https://ccbb.com.br/img.jpg" />
        <p>Entrada gratuita com retirada de ingressos.</p>
      </article>
    </html>
    """
    eventos = extrair_eventos_html_ccbb(html_sample)
    assert len(eventos) == 1
    assert eventos[0]["name"] == "Mostra de Cinema Clássico"
    assert eventos[0]["is_free"] is True


def test_coletar_eventos_ccbb_fallback_e_metricas(ccbb_offline):
    eventos, metricas = coletar_eventos_ccbb_com_metricas(permitir_fallback=True)
    assert {evento["id_evento"] for evento in eventos} == {"CCB-vence-hoje", "CCB-vence-amanha"}
    assert all(evento["origem_tipo"] == "snapshot" for evento in eventos)
    assert metricas.executado_em == "2026-12-06T22:00:00-03:00"
    assert metricas.tentativa_rede is True
    assert metricas.sucesso_rede is False
    assert metricas.usou_fallback is True
    assert metricas.eventos_brutos == 3
    assert metricas.eventos_validos == 2
    assert metricas.quantidade_descartados_vencidos == 1
    assert metricas.distribuicao_categoria == {"Exposições e Artes Visuais": 2}


def test_coletar_eventos_ccbb_sem_fallback(ccbb_offline):
    eventos, metricas = coletar_eventos_ccbb_com_metricas(permitir_fallback=False)
    assert eventos == []
    assert metricas.usou_fallback is False
    assert metricas.eventos_validos == 0


def test_salvar_csv_json_ccbb_atomico(tmp_path: Path, ccbb_offline):
    eventos, metricas = coletar_eventos_ccbb_com_metricas(permitir_fallback=True)
    csv_file = tmp_path / "ccbb.csv"
    json_file = tmp_path / "ccbb.json"
    met_file = tmp_path / "ccbb_met.json"

    salvar_csv_ccbb(eventos, destino=csv_file)
    salvar_json_ccbb(eventos, destino=json_file)
    salvar_metricas_ccbb(metricas, destino=met_file)

    assert csv_file.exists()
    assert json_file.exists()
    assert met_file.exists()

    with open(csv_file, "r", encoding="utf-8-sig") as f:
        header = next(csv.reader(f))
        assert header == COLUNAS_EVENTOS

    with open(json_file, "r", encoding="utf-8") as f:
        data = json.load(f)
        assert len(data) == len(eventos) == 2


def test_sincronizar_supabase_ccbb(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://exemplo.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "chave-teste")

    evento = normalizar_evento_ccbb(_FALLBACK_CCBB_EVENTS[0], agora="2026-11-19T08:00:00")
    assert evento is not None

    mock_resp = MagicMock(status_code=201)
    mock_client = MagicMock()
    mock_client.__enter__.return_value.post.return_value = mock_resp

    with patch("dados.scraper.ccbb_eventos.httpx.Client", return_value=mock_client):
        total = sincronizar_supabase_ccbb([evento])

    assert total == 1
    args, kwargs = mock_client.__enter__.return_value.post.call_args
    assert "on_conflict=id_evento" in args[0]

