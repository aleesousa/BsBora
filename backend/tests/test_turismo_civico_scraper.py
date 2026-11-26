"""Testes unitários para o Coletor de Turismo Cívico & Solenidades Candangas (dados/scraper/turismo_civico_eventos.py)."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from dados.scraper.turismo_civico_eventos import (
    COLUNAS_EVENTOS,
    _calcular_proximo_primeiro_domingo,
    coletar_eventos_turismo_civico,
    coletar_eventos_turismo_civico_com_metricas,
    salvar_csv_turismo_civico,
    salvar_json_turismo_civico,
    salvar_metricas_turismo_civico,
)


def test_coleta_turismo_civico_metricas_contrato_canonico():
    eventos, metricas = coletar_eventos_turismo_civico_com_metricas()
    assert len(eventos) >= 13
    assert metricas.eventos_validos == len(eventos)
    assert metricas.total_solenidades_palacios >= 7
    assert metricas.total_memoria_historica >= 5
    assert metricas.total_gratuitos >= 12

    for ev in eventos:
        for col in COLUNAS_EVENTOS:
            assert col in ev, f"Coluna obrigatória '{col}' ausente no evento {ev.get('id_evento')}"
        assert ev["fonte"] == "turismo_civico"
        assert len(ev["hash_conteudo"]) == 64
        assert ev["publicado"] is True


def test_turismo_civico_georreferenciamento_e_ra():
    eventos, _ = coletar_eventos_turismo_civico_com_metricas()
    ras_esperadas = {"Plano Piloto", "Núcleo Bandeirante", "Park Way", "Ceilândia"}

    for ev in eventos:
        ra = ev["regiao_administrativa"]
        assert ra in ras_esperadas, f"RA inesperada para atrativo cívico do DF: {ra}"
        lat = ev["latitude"]
        lon = ev["longitude"]
        assert -16.1 <= lat <= -15.6, f"Latitude fora do DF: {lat}"
        assert -48.3 <= lon <= -47.7, f"Longitude fora do DF: {lon}"


def test_turismo_civico_gratuidade_e_regras():
    eventos = coletar_eventos_turismo_civico()

    troca = next((ev for ev in eventos if "troca-da-bandeira" in ev["id_evento"]), None)
    assert troca is not None
    assert troca["gratuito"] is True
    assert troca["dia_semana"] == "domingo"
    assert "Praça dos Três Poderes" in troca["local_nome"]

    itamaraty = next((ev for ev in eventos if "itamaraty" in ev["id_evento"]), None)
    assert itamaraty is not None
    assert itamaraty["gratuito"] is True

    catetinho = next((ev for ev in eventos if "catetinho" in ev["id_evento"]), None)
    assert catetinho is not None
    assert catetinho["gratuito"] is True
    assert catetinho["regiao_administrativa"] == "Park Way"

    memorial_jk = next((ev for ev in eventos if "memorial-jk" in ev["id_evento"]), None)
    assert memorial_jk is not None
    assert memorial_jk["gratuito"] is False
    assert memorial_jk["preco_minimo"] == 5.0


def test_calculo_dinamico_proximo_primeiro_domingo():
    ref_1 = datetime(2026, 11, 24)  # Terça-feira final de novembro
    domingo_1 = _calcular_proximo_primeiro_domingo(ref_1)
    # Primeiro domingo de dezembro de 2026 é 06/12/2026
    assert domingo_1.weekday() == 6
    assert domingo_1.day <= 7
    assert domingo_1.month == 12
    assert domingo_1.year == 2026


def test_salvar_csv_json_turismo_civico_atomico(tmp_path: Path):
    eventos, metricas = coletar_eventos_turismo_civico_com_metricas()
    csv_file = tmp_path / "teste_civico.csv"
    json_file = tmp_path / "teste_civico.json"
    met_file = tmp_path / "teste_civico_metricas.json"

    salvar_csv_turismo_civico(eventos, csv_file)
    salvar_json_turismo_civico(eventos, json_file)
    salvar_metricas_turismo_civico(metricas, met_file)

    assert csv_file.is_file()
    assert json_file.is_file()
    assert met_file.is_file()

    linhas = csv_file.read_text(encoding="utf-8-sig").splitlines()
    assert len(linhas) == len(eventos) + 1

    dados = json.loads(json_file.read_text(encoding="utf-8"))
    assert len(dados) == len(eventos)
    assert dados[0]["id_evento"] == eventos[0]["id_evento"]

