"""Testes unitários para o Coletor de Esportes, Corridas de Rua e Lazer (dados/scraper/esportes_corridas_eventos.py)."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from dados.scraper import esportes_corridas_eventos
from dados.scraper.esportes_corridas_eventos import (
    COLUNAS_EVENTOS,
    coletar_eventos_esportes_com_metricas,
    salvar_csv_esportes,
    salvar_json_esportes,
    salvar_metricas_esportes,
)


def test_coleta_esportes_metricas_contrato_canonico():
    eventos, metricas = coletar_eventos_esportes_com_metricas()
    assert len(eventos) >= 10
    assert metricas.eventos_validos == len(eventos)
    assert metricas.total_corridas > 0
    assert metricas.total_ao_ar_livre > 0
    assert metricas.total_gratuitos >= 3

    for ev in eventos:
        for col in COLUNAS_EVENTOS:
            assert col in ev, f"Coluna obrigatória '{col}' ausente no evento {ev.get('id_evento')}"
        assert ev["categoria"] == "Esporte e Bem-Estar"
        assert len(ev["hash_conteudo"]) == 16
        assert ev["publicado"] is True


def test_esportes_georreferenciamento_e_ra_brasilia():
    eventos, _ = coletar_eventos_esportes_com_metricas()
    ras_validas = {
        "Plano Piloto",
        "Lago Sul",
        "Lago Norte",
        "Jardim Botânico",
        "Taguatinga",
        "Brazlândia",
        "Águas Claras",
        "Guará",
        "Sudoeste/Octogonal",
        "Parque Nacional",
    }

    for ev in eventos:
        ra = ev["regiao_administrativa"]
        assert ra in ras_validas, f"RA inválida para DF: {ra}"
        lat = ev["latitude"]
        lon = ev["longitude"]
        assert -16.5 <= lat <= -15.4, f"Latitude fora do DF: {lat}"
        assert -48.5 <= lon <= -47.2, f"Longitude fora do DF: {lon}"


def test_esportes_gratuidade_e_recorrentes():
    eventos, _ = coletar_eventos_esportes_com_metricas()
    eixao = next((ev for ev in eventos if "eixao" in ev["id_evento"]), None)
    assert eixao is not None
    assert eixao["gratuito"] is True
    assert eixao["preco_minimo"] == 0.0
    assert "Plano Piloto" in eixao["regiao_administrativa"]

    circuito_estacoes = next((ev for ev in eventos if "circuito_estacoes" in ev["id_evento"]), None)
    assert circuito_estacoes is not None
    assert circuito_estacoes["gratuito"] is False
    assert circuito_estacoes["preco_minimo"] > 0.0


def test_kartodromo_usa_o_domingo_do_sabado_agendado(monkeypatch):
    class DomingoFixo(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 6, 12, tzinfo=tz)

    monkeypatch.setattr(esportes_corridas_eventos, "datetime", DomingoFixo)
    eventos, _ = coletar_eventos_esportes_com_metricas()
    kartodromo = next(ev for ev in eventos if ev["id_evento"] == "esportes_kartodromo_ayrton_senna_guara")
    assert (kartodromo["data_inicio"], kartodromo["data_fim"]) == ("2026-12-12", "2026-12-13")


def test_salvar_csv_json_esportes_atomico(tmp_path: Path):
    eventos, metricas = coletar_eventos_esportes_com_metricas()
    csv_file = tmp_path / "teste_esportes.csv"
    json_file = tmp_path / "teste_esportes.json"
    met_file = tmp_path / "teste_esportes_metricas.json"

    salvar_csv_esportes(eventos, csv_file)
    salvar_json_esportes(eventos, json_file)
    salvar_metricas_esportes(metricas, met_file)

    assert csv_file.is_file()
    assert json_file.is_file()
    assert met_file.is_file()

    linhas = csv_file.read_text(encoding="utf-8-sig").splitlines()
    assert len(linhas) == len(eventos) + 1  # Header + N eventos

    dados = json.loads(json_file.read_text(encoding="utf-8"))
    assert len(dados) == len(eventos)
    assert dados[0]["id_evento"] == eventos[0]["id_evento"]
