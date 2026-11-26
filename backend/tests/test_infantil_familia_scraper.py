"""Testes unitários para o Coletor de Família, Infantil e Atividades Educativas (dados/scraper/infantil_familia_eventos.py)."""

from __future__ import annotations

import json
from pathlib import Path

from dados.scraper.infantil_familia_eventos import (
    COLUNAS_EVENTOS,
    coletar_eventos_infantil_com_metricas,
    coletar_eventos_infantil_familia,
    salvar_csv_infantil,
    salvar_json_infantil,
    salvar_metricas_infantil,
)


def test_coleta_infantil_metricas_contrato_canonico():
    eventos, metricas = coletar_eventos_infantil_com_metricas()
    assert len(eventos) >= 12
    assert metricas.eventos_validos == len(eventos)
    assert metricas.total_atividades_ciencias >= 3
    assert metricas.total_natureza_parques >= 8
    assert metricas.total_gratuitos >= 7

    for ev in eventos:
        for col in COLUNAS_EVENTOS:
            assert col in ev, f"Coluna obrigatória '{col}' ausente no evento {ev.get('id_evento')}"
        assert ev["fonte"] == "infantil_familia"
        assert len(ev["hash_conteudo"]) == 64
        assert ev["publicado"] is True


def test_infantil_georreferenciamento_e_ra():
    eventos, _ = coletar_eventos_infantil_com_metricas()
    ras_esperadas = {"Plano Piloto", "Park Way", "Jardim Botânico", "Taguatinga", "Gama", "Águas Claras", "Guará"}

    for ev in eventos:
        ra = ev["regiao_administrativa"]
        assert ra in ras_esperadas, f"RA inesperada para atrativo infantil do DF: {ra}"
        lat = ev["latitude"]
        lon = ev["longitude"]
        assert -16.15 <= lat <= -15.65, f"Latitude fora do DF: {lat}"
        assert -48.2 <= lon <= -47.7, f"Longitude fora do DF: {lon}"


def test_infantil_gratuidade_e_precos():
    eventos = coletar_eventos_infantil_familia()

    planetario = next((ev for ev in eventos if "planetario" in ev["id_evento"]), None)
    assert planetario is not None
    assert planetario["gratuito"] is True
    assert planetario["preco_minimo"] == 0.0

    zoo = next((ev for ev in eventos if "zoologico" in ev["id_evento"]), None)
    assert zoo is not None
    assert zoo["gratuito"] is False
    assert zoo["preco_minimo"] == 5.0

    nicolandia = next((ev for ev in eventos if "nicolandia" in ev["id_evento"]), None)
    assert nicolandia is not None
    assert nicolandia["gratuito"] is False
    assert nicolandia["preco_minimo"] == 40.0

    fazendinha = next((ev for ev in eventos if "fazendinha" in ev["id_evento"]), None)
    assert fazendinha is not None
    assert fazendinha["gratuito"] is False
    assert fazendinha["preco_minimo"] == 35.0


def test_salvar_csv_json_infantil_atomico(tmp_path: Path):
    eventos, metricas = coletar_eventos_infantil_com_metricas()
    csv_file = tmp_path / "teste_infantil.csv"
    json_file = tmp_path / "teste_infantil.json"
    met_file = tmp_path / "teste_infantil_metricas.json"

    salvar_csv_infantil(eventos, csv_file)
    salvar_json_infantil(eventos, json_file)
    salvar_metricas_infantil(metricas, met_file)

    assert csv_file.is_file()
    assert json_file.is_file()
    assert met_file.is_file()

    linhas = csv_file.read_text(encoding="utf-8-sig").splitlines()
    assert len(linhas) == len(eventos) + 1

    dados = json.loads(json_file.read_text(encoding="utf-8"))
    assert len(dados) == len(eventos)
    assert dados[0]["id_evento"] == eventos[0]["id_evento"]
