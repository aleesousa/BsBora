"""Testes unitários para o Coletor de Ecoturismo, Cachoeiras e Natureza Ativa (dados/scraper/ecoturismo_natureza_eventos.py)."""

from __future__ import annotations

import json
from pathlib import Path

from dados.scraper.ecoturismo_natureza_eventos import (
    COLUNAS_EVENTOS,
    coletar_eventos_ecoturismo_com_metricas,
    coletar_eventos_ecoturismo_natureza,
    salvar_csv_ecoturismo,
    salvar_json_ecoturismo,
    salvar_metricas_ecoturismo,
)


def test_coleta_ecoturismo_metricas_contrato_canonico():
    eventos, metricas = coletar_eventos_ecoturismo_com_metricas()
    assert len(eventos) >= 12
    assert metricas.eventos_validos == len(eventos)
    assert metricas.total_cachoeiras_aventura >= 3
    assert metricas.total_parques_trilhas >= 9
    assert metricas.total_gratuitos >= 9

    for ev in eventos:
        for col in COLUNAS_EVENTOS:
            assert col in ev, f"Coluna obrigatória '{col}' ausente no evento {ev.get('id_evento')}"
        assert ev["fonte"] == "ecoturismo_natureza"
        assert len(ev["hash_conteudo"]) == 64
        assert ev["publicado"] is True


def test_ecoturismo_georreferenciamento_e_ra():
    eventos, _ = coletar_eventos_ecoturismo_com_metricas()
    ras_esperadas = {
        "Brazlândia",
        "Santa Maria",
        "Taguatinga",
        "Plano Piloto",
        "Lago Sul",
        "Lago Norte",
        "Águas Claras",
        "Planaltina",
        "Jardim Botânico",
        "Samambaia",
        "Riacho Fundo",
    }

    for ev in eventos:
        ra = ev["regiao_administrativa"]
        assert ra in ras_esperadas, f"RA inesperada para atrativo de ecoturismo do DF: {ra}"
        lat = ev["latitude"]
        lon = ev["longitude"]
        assert -16.2 <= lat <= -15.4, f"Latitude fora do DF: {lat}"
        assert -48.4 <= lon <= -47.5, f"Longitude fora do DF: {lon}"


def test_ecoturismo_gratuidade_e_day_use():
    eventos = coletar_eventos_ecoturismo_natureza()

    tororo = next((ev for ev in eventos if "tororo" in ev["id_evento"]), None)
    assert tororo is not None
    assert tororo["gratuito"] is True
    assert tororo["preco_minimo"] == 0.0

    flona = next((ev for ev in eventos if "flona" in ev["id_evento"]), None)
    assert flona is not None
    assert flona["gratuito"] is True

    olhos = next((ev for ev in eventos if "olhos-dagua" in ev["id_evento"]), None)
    assert olhos is not None
    assert olhos["gratuito"] is True

    poco_azul = next((ev for ev in eventos if "poco-azul" in ev["id_evento"]), None)
    assert poco_azul is not None
    assert poco_azul["gratuito"] is False
    assert poco_azul["preco_minimo"] == 25.0

    chapada = next((ev for ev in eventos if "chapada-imperial" in ev["id_evento"]), None)
    assert chapada is not None
    assert chapada["gratuito"] is False
    assert chapada["preco_minimo"] == 120.0


def test_salvar_csv_json_ecoturismo_atomico(tmp_path: Path):
    eventos, metricas = coletar_eventos_ecoturismo_com_metricas()
    csv_file = tmp_path / "teste_eco.csv"
    json_file = tmp_path / "teste_eco.json"
    met_file = tmp_path / "teste_eco_metricas.json"

    salvar_csv_ecoturismo(eventos, csv_file)
    salvar_json_ecoturismo(eventos, json_file)
    salvar_metricas_ecoturismo(metricas, met_file)

    assert csv_file.is_file()
    assert json_file.is_file()
    assert met_file.is_file()

    linhas = csv_file.read_text(encoding="utf-8-sig").splitlines()
    assert len(linhas) == len(eventos) + 1

    dados = json.loads(json_file.read_text(encoding="utf-8"))
    assert len(dados) == len(eventos)
    assert dados[0]["id_evento"] == eventos[0]["id_evento"]
