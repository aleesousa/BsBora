"""Testes unitários para o Coletor de Comunidades Tech e RPG (Luma e Meetup).

Arquivo: dados/scraper/luma_meetup_eventos.py
"""

import csv
import json
from pathlib import Path

from dados.scraper.luma_meetup_eventos import (
    COLUNAS_EVENTOS,
    _FALLBACK_TECH_RPG_EVENTS,
    coletar_eventos_tech_rpg_com_metricas,
    salvar_csv_tech_rpg,
    salvar_json_tech_rpg,
    salvar_metricas_tech_rpg,
)


def test_contrato_colunas_eventos_tech_rpg():
    eventos, metricas = coletar_eventos_tech_rpg_com_metricas(permitir_fallback=True)
    assert len(eventos) >= 5

    for ev in eventos:
        # Garante presença e integridade de todas as 23 colunas
        for col in COLUNAS_EVENTOS:
            assert col in ev, f"Coluna faltante: {col}"

        assert ev["id_evento"].startswith("TEC-")
        assert ev["regiao_administrativa"] == "Plano Piloto"
        assert ev["latitude"] is not None and -16.12 <= ev["latitude"] <= -15.42
        assert ev["longitude"] is not None and -48.35 <= ev["longitude"] <= -47.22
        assert len(ev["hash_conteudo"]) == 16
        assert ev["publicado"] is True


def test_cobertura_fontes_luma_e_meetup():
    eventos, metricas = coletar_eventos_tech_rpg_com_metricas(permitir_fallback=True)
    fontes = {ev["fonte"] for ev in eventos}
    assert "luma" in fontes
    assert "meetup" in fontes

    nomes = [ev["nome_evento"].lower() for ev in eventos]
    # Encontros de IA ou Python
    assert any("ai" in n or "python" in n or "aws" in n for n in nomes)
    # Mesas de RPG ou Board Games
    assert any("rpg" in n or "board games" in n or "d&d" in n for n in nomes)


def test_metricas_telemetria_tech_rpg():
    eventos, metricas = coletar_eventos_tech_rpg_com_metricas(permitir_fallback=True)
    assert metricas.total_coletados == len(eventos)
    assert metricas.total_validos == len(eventos)
    assert metricas.eventos_validos == len(eventos)
    assert metricas.total_gratuitos >= 5
    assert "Plano Piloto" in metricas.distribuicao_ra
    assert "Tecnologia e Inovação" in metricas.distribuicao_categoria
    assert "Geek, RPG e Tabuleiros" in metricas.distribuicao_categoria


def test_salvar_csv_json_tech_rpg_atomico(tmp_path: Path):
    eventos, metricas = coletar_eventos_tech_rpg_com_metricas(permitir_fallback=True)
    csv_file = tmp_path / "comunidades.csv"
    json_file = tmp_path / "comunidades.json"
    met_file = tmp_path / "comunidades_met.json"

    salvar_csv_tech_rpg(eventos, caminho=csv_file)
    salvar_json_tech_rpg(eventos, caminho=json_file)
    salvar_metricas_tech_rpg(metricas, caminho=met_file)

    assert csv_file.is_file()
    assert json_file.is_file()
    assert met_file.is_file()

    # Validação do cabeçalho CSV utf-8-sig com BOM
    with open(csv_file, "r", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        header = next(reader)
        assert header == COLUNAS_EVENTOS

    # Validação do JSON estruturado
    dados = json.loads(json_file.read_text(encoding="utf-8"))
    assert len(dados) == len(eventos)
    assert dados[0]["id_evento"] == eventos[0]["id_evento"]
