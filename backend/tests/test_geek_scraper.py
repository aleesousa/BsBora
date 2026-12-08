"""Testes unitários para o Coletor Geek e Torneios de Brasília (dados/scraper/geek_eventos.py)."""

import csv
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from dados.scraper.geek_eventos import (
    COLUNAS_EVENTOS,
    _FALLBACK_GEEK_EVENTS,
    coletar_eventos_geek,
    coletar_eventos_geek_com_metricas,
    coordenadas_dentro_df,
    inferir_categoria_geek,
    normalizar_evento_geek,
    normalizar_texto_chave,
    resolver_regiao_administrativa,
    salvar_csv_geek,
    salvar_json_geek,
    salvar_metricas_geek,
    sincronizar_supabase_geek,
)


def test_normalizar_texto_chave():
    assert normalizar_texto_chave("Torneio de Pokémon — Asa Norte") == "torneio de pokemon - asa norte"
    assert normalizar_texto_chave(None) == ""


def test_resolver_regiao_administrativa_geek():
    assert resolver_regiao_administrativa("Asa Norte", "CLN 307") == "Plano Piloto"
    assert resolver_regiao_administrativa("Águas Claras", "Rua 25 Sul") == "Águas Claras"
    assert resolver_regiao_administrativa(None, "Pavilhão do Parque da Cidade") == "Plano Piloto"
    # Espacial
    assert resolver_regiao_administrativa(None, None, lat=-15.8398, lon=-48.0267) == "Águas Claras"


def test_coordenadas_dentro_df():
    assert coordenadas_dentro_df(-15.7944, -47.8872) is True
    assert coordenadas_dentro_df(-23.5505, -46.6333) is False  # SP


def test_inferir_categoria_geek():
    assert inferir_categoria_geek("Torneio de Tekken 8 e Street Fighter", "https://start.gg/t1") == "Torneios e eSports"
    assert inferir_categoria_geek("Noite de Magic Commander TCG", "https://asgard.app.br/tcg") == "Card Games (TCG)"
    assert inferir_categoria_geek("Tarde de Jogos de Tabuleiro Modernos", "https://bgc.com.br") == "Jogos de Tabuleiro e RPG"
    assert inferir_categoria_geek("Anime Summit Brasília Cosplay", "https://animesummit.com.br") == "Cultura Pop e Anime"


def test_normalizar_evento_geek_completo():
    raw = _FALLBACK_GEEK_EVENTS[0]
    ev = normalizar_evento_geek(raw, agora="2026-11-19T08:00:00")
    assert ev is not None
    assert ev["id_evento"].startswith("GEEK-")
    assert "Tekken 8" in ev["nome_evento"]
    assert ev["regiao_administrativa"] == "Plano Piloto"
    assert ev["dia_semana"] == "sábado"
    assert ev["hora_inicio"] == "14:00"
    assert ev["publicado"] is True
    assert len(ev["hash_conteudo"]) == 16
    for col in COLUNAS_EVENTOS:
        assert col in ev


def test_coletar_eventos_geek_fallback_e_metricas(monkeypatch):
    from dados.scraper import geek_eventos as geek_mod

    monkeypatch.setattr(geek_mod, "httpx", None)
    eventos, metricas = coletar_eventos_geek_com_metricas(permitir_fallback=True)
    assert len(eventos) >= 5
    assert metricas.eventos_validos == len(eventos)
    assert metricas.usou_fallback is True
    assert "Plano Piloto" in metricas.distribuicao_ra
    assert "Card Games (TCG)" in metricas.distribuicao_categoria


def test_salvar_csv_json_geek_atomico(tmp_path: Path):
    eventos, metricas = coletar_eventos_geek_com_metricas(permitir_fallback=True)
    csv_file = tmp_path / "geek.csv"
    json_file = tmp_path / "geek.json"
    met_file = tmp_path / "geek_met.json"

    salvar_csv_geek(eventos, destino=csv_file)
    salvar_json_geek(eventos, destino=json_file)
    salvar_metricas_geek(metricas, destino=met_file)

    assert csv_file.exists()
    assert json_file.exists()
    assert met_file.exists()

    with open(csv_file, "r", encoding="utf-8-sig") as f:
        header = next(csv.reader(f))
        assert header == COLUNAS_EVENTOS

    with open(json_file, "r", encoding="utf-8") as f:
        data = json.load(f)
        assert len(data) == len(eventos)


def test_sincronizar_supabase_geek(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://exemplo.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "chave-teste")

    evento = normalizar_evento_geek(_FALLBACK_GEEK_EVENTS[0], agora="2026-11-19T08:00:00")
    assert evento is not None

    mock_resp = MagicMock(status_code=201)
    mock_client = MagicMock()
    mock_client.__enter__.return_value.post.return_value = mock_resp

    with patch("dados.scraper.geek_eventos.httpx.Client", return_value=mock_client):
        total = sincronizar_supabase_geek([evento])

    assert total == 1
    args, kwargs = mock_client.__enter__.return_value.post.call_args
    assert "on_conflict=id_evento" in args[0]



def test_extrair_eventos_calendario_nerd_html():
    from dados.scraper.geek_eventos import extrair_eventos_calendario_nerd_html

    html_sample = """
    <div class="card">
      <h4>13º Feirão de Boardgames</h4>
      <div class="cn-ev-meta"><i class="bi bi-calendar-week"></i> <span>12/12/2026</span></div>
      <div class="cn-ev-meta"><i class="bi bi-geo-alt"></i> <span>BRASÍLIA/DF</span></div>
      <a class="btn" href="https://calendarionerd.com.br/evento/13-feirao-de-boardgames/">Ver mais</a>
    </div>
    <div class="card">
      <h4>Evento SP</h4>
      <div class="cn-ev-meta"><i class="bi bi-calendar-week"></i> <span>13/12/2026</span></div>
      <div class="cn-ev-meta"><i class="bi bi-geo-alt"></i> <span>SÃO PAULO/SP</span></div>
      <a class="btn" href="https://calendarionerd.com.br/evento/evento-sp/">Ver mais</a>
    </div>
    """
    eventos = extrair_eventos_calendario_nerd_html(html_sample)
    assert len(eventos) == 1
    assert eventos[0]["id"] == "cln-13-feirao-de-boardgames"
    assert eventos[0]["source"] == "calendario_nerd"
    assert eventos[0]["start_date"] == "2026-12-12"
