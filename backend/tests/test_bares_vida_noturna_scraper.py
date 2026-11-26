"""Testes unitários para o Coletor de Bares, Pubs e Vida Noturna (dados/scraper/bares_vida_noturna_eventos.py)."""

from __future__ import annotations

import json
from pathlib import Path

from dados.scraper.bares_vida_noturna_eventos import (
    COLUNAS_EVENTOS,
    coletar_eventos_bares_com_metricas,
    salvar_csv_bares,
    salvar_json_bares,
    salvar_metricas_bares,
)


def test_coleta_bares_contrato_canonico_e_cobertura_ras():
    eventos, metricas = coletar_eventos_bares_com_metricas()
    assert len(eventos) >= 20
    assert metricas.eventos_validos == len(eventos)
    assert metricas.total_gratuitos >= 10
    assert metricas.total_pagos >= 5

    ras = {ev["regiao_administrativa"] for ev in eventos}
    assert {"Plano Piloto", "Águas Claras", "Taguatinga", "Guará", "Samambaia", "Ceilândia", "Sudoeste/Octogonal"}.issubset(ras)

    for ev in eventos:
        for col in COLUNAS_EVENTOS:
            assert col in ev, f"Coluna faltante: {col}"
        assert ev["id_evento"].startswith("BAR-")
        assert ev["fonte"] == "bares_vida_noturna"
        assert -16.2 <= ev["latitude"] <= -15.4
        assert -48.5 <= ev["longitude"] <= -47.2
        assert len(ev["hash_conteudo"]) == 16
        assert ev["publicado"] is True


def test_salvar_csv_json_bares_atomico(tmp_path: Path):
    eventos, metricas = coletar_eventos_bares_com_metricas()
    csv_f = tmp_path / "bares.csv"
    json_f = tmp_path / "bares.json"
    met_f = tmp_path / "bares_met.json"

    salvar_csv_bares(eventos, csv_f)
    salvar_json_bares(eventos, json_f)
    salvar_metricas_bares(metricas, met_f)

    assert csv_f.is_file()
    assert json_f.is_file()
    assert met_f.is_file()
    assert len(json.loads(json_f.read_text(encoding="utf-8"))) == len(eventos)
