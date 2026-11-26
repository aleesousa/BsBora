"""Testes unitários para o Coletor de Espaços Culturais Públicos e Cena Independente.

Arquivo: dados/scraper/espacos_culturais_eventos.py
"""

import csv
import json
from pathlib import Path

from dados.scraper.espacos_culturais_eventos import (
    COLUNAS_EVENTOS,
    _FALLBACK_CULTURAIS_EVENTS,
    coletar_eventos_culturais_com_metricas,
    salvar_csv_culturais,
    salvar_json_culturais,
    salvar_metricas_culturais,
)


def test_contrato_colunas_eventos_culturais():
    eventos, metricas = coletar_eventos_culturais_com_metricas(permitir_fallback=True)
    assert len(eventos) >= 8

    for ev in eventos:
        # Garante presença e ordem de todas as 23 colunas
        for col in COLUNAS_EVENTOS:
            assert col in ev, f"Coluna faltante: {col}"

        assert ev["id_evento"].startswith("CUL-")
        assert ev["regiao_administrativa"] in ("Plano Piloto", "SIA", "Samambaia", "Taguatinga", "Planaltina", "Gama")
        assert ev["latitude"] is not None and -16.12 <= ev["latitude"] <= -15.42
        assert ev["longitude"] is not None and -48.35 <= ev["longitude"] <= -47.22
        assert len(ev["hash_conteudo"]) == 16
        assert ev["publicado"] is True


def test_cobertura_polos_culturais_e_fontes():
    eventos, metricas = coletar_eventos_culturais_com_metricas(permitir_fallback=True)
    fontes = {ev["fonte"] for ev in eventos}
    assert "caixa_cultural" in fontes
    assert "renato_russo" in fontes
    assert "cine_brasilia" in fontes
    assert "shotgun_cena_indie" in fontes

    locais = [ev["local_nome"] for ev in eventos]
    assert any("Caixa Cultural" in l for l in locais)
    assert any("Renato Russo" in l for l in locais)
    assert any("Cine Brasília" in l for l in locais)
    assert any("Infinu" in l for l in locais)


def test_metricas_telemetria_culturais():
    eventos, metricas = coletar_eventos_culturais_com_metricas(permitir_fallback=True)
    assert metricas.total_coletados == len(eventos)
    assert metricas.total_validos == len(eventos)
    assert metricas.total_gratuitos > 0
    assert metricas.total_pagos > 0
    assert "Plano Piloto" in metricas.distribuicao_ra
    assert "Cinema e Audiovisual" in metricas.distribuicao_categoria
    assert "Teatro e Artes Cênicas" in metricas.distribuicao_categoria


def test_salvar_csv_json_culturais_atomico(tmp_path: Path):
    eventos, metricas = coletar_eventos_culturais_com_metricas(permitir_fallback=True)
    csv_file = tmp_path / "culturais.csv"
    json_file = tmp_path / "culturais.json"
    met_file = tmp_path / "culturais_met.json"

    salvar_csv_culturais(eventos, caminho=csv_file)
    salvar_json_culturais(eventos, caminho=json_file)
    salvar_metricas_culturais(metricas, caminho=met_file)

    assert csv_file.is_file()
    assert json_file.is_file()
    assert met_file.is_file()

    # Validação do cabeçalho CSV utf-8-sig
    with open(csv_file, "r", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        header = next(reader)
        assert header == COLUNAS_EVENTOS

    # Validação do JSON
    dados = json.loads(json_file.read_text(encoding="utf-8"))
    assert len(dados) == len(eventos)
    assert dados[0]["id_evento"] == eventos[0]["id_evento"]

