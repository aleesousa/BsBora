"""Testes unitários para o Coletor de Gastronomia Tradicional e Feiras de Rua (dados/scraper/gastronomia_feiras_eventos.py)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from dados.scraper import gastronomia_feiras_eventos
from dados.scraper.gastronomia_feiras_eventos import (
    COLUNAS_EVENTOS,
    coletar_eventos_gastronomia_com_metricas,
    salvar_csv_gastronomia,
    salvar_json_gastronomia,
    salvar_metricas_gastronomia,
)


def test_coleta_gastronomia_metricas_contrato_canonico():
    eventos, metricas = coletar_eventos_gastronomia_com_metricas()
    assert len(eventos) >= 8
    assert metricas.eventos_validos == len(eventos)
    assert metricas.total_feiras_populares >= 5
    assert metricas.total_circuitos_festivais >= 2
    assert metricas.total_gratuitos >= 5

    for ev in eventos:
        for col in COLUNAS_EVENTOS:
            assert col in ev, f"Coluna obrigatória '{col}' ausente no evento {ev.get('id_evento')}"
        assert ev["categoria"] == "Gastronomia, Lazer e Feiras"
        assert len(ev["hash_conteudo"]) == 16
        assert ev["publicado"] is True


def test_gastronomia_georreferenciamento_e_ra_brasilia():
    eventos, _ = coletar_eventos_gastronomia_com_metricas()
    ras_validas = {
        "Plano Piloto",
        "Lago Norte",
        "Guará",
        "Ceilândia",
        "Taguatinga",
        "Águas Claras",
        "Lago Sul",
        "Sobradinho",
        "Núcleo Bandeirante",
        "SIA",
        "Vicente Pires",
    }

    for ev in eventos:
        ra = ev["regiao_administrativa"]
        assert ra in ras_validas, f"RA inválida para DF: {ra}"
        lat = ev["latitude"]
        lon = ev["longitude"]
        assert -16.5 <= lat <= -15.4, f"Latitude fora do DF: {lat}"
        assert -48.5 <= lon <= -47.2, f"Longitude fora do DF: {lon}"


def test_gastronomia_gratuidade_e_regras_preco():
    eventos, _ = coletar_eventos_gastronomia_com_metricas()
    torre = next((ev for ev in eventos if "torre-de-tv" in ev["id_evento"]), None)
    assert torre is not None
    assert torre["gratuito"] is True
    assert torre["preco_minimo"] == 0.0
    assert "Plano Piloto" in torre["regiao_administrativa"]

    quituart = next((ev for ev in eventos if "quituart" in ev["id_evento"]), None)
    assert quituart is not None
    assert quituart["gratuito"] is True
    assert quituart["regiao_administrativa"] == "Lago Norte"

    rest_week = next((ev for ev in eventos if "restaurant-week" in ev["id_evento"]), None)
    assert rest_week is not None
    assert rest_week["gratuito"] is False
    assert rest_week["preco_minimo"] > 0.0


@pytest.mark.parametrize(
    ("data_coleta", "sexta", "sabado"),
    [
        ("2026-12-04", "2026-12-04", "2026-12-05"),
        ("2026-12-05", "2026-12-11", "2026-12-05"),
        ("2026-12-06", "2026-12-11", "2026-12-12"),
    ],
)
def test_periodos_recorrentes_usam_o_domingo_da_data_de_inicio(monkeypatch, data_coleta, sexta, sabado):
    class DataFixa(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.fromisoformat(data_coleta).replace(hour=12, tzinfo=tz)

    monkeypatch.setattr(gastronomia_feiras_eventos, "datetime", DataFixa)
    eventos, _ = coletar_eventos_gastronomia_com_metricas()
    por_id = {evento["id_evento"]: evento for evento in eventos}
    inicio_sexta = datetime.fromisoformat(sexta).date()
    inicio_sabado = datetime.fromisoformat(sabado).date()
    periodos = {
        "FEIRA-mane-mercado-brasilia": (inicio_sexta, 2),
        "FEIRA-quituart-lago-norte": (inicio_sexta, 2),
        "FEIRA-torre-de-tv-gastronomia": (inicio_sabado, 1),
        "FEST-restaurant-week-brasilia": (inicio_sabado + timedelta(weeks=1), 1),
        "FEST-comida-di-buteco-df": (inicio_sexta, 9),
    }
    for id_evento, (inicio, duracao_dias) in periodos.items():
        assert por_id[id_evento]["data_inicio"] == inicio.isoformat(), id_evento
        assert por_id[id_evento]["data_fim"] == (inicio + timedelta(days=duracao_dias)).isoformat(), id_evento


def test_salvar_csv_json_gastronomia_atomico(tmp_path: Path):
    eventos, metricas = coletar_eventos_gastronomia_com_metricas()
    csv_file = tmp_path / "teste_gastronomia.csv"
    json_file = tmp_path / "teste_gastronomia.json"
    met_file = tmp_path / "teste_gastronomia_metricas.json"

    salvar_csv_gastronomia(eventos, csv_file)
    salvar_json_gastronomia(eventos, json_file)
    salvar_metricas_gastronomia(metricas, met_file)

    assert csv_file.is_file()
    assert json_file.is_file()
    assert met_file.is_file()

    linhas = csv_file.read_text(encoding="utf-8-sig").splitlines()
    assert len(linhas) == len(eventos) + 1  # Header + N eventos

    dados = json.loads(json_file.read_text(encoding="utf-8"))
    assert len(dados) == len(eventos)
    assert dados[0]["id_evento"] == eventos[0]["id_evento"]

