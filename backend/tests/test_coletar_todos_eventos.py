"""Testes unitários para o Orquestrador Unificado de Eventos (dados/scraper/coletar_todos_eventos.py)."""

import csv
import json
from pathlib import Path
from unittest.mock import patch

from dados.scraper.coletar_todos_eventos import (
    COLUNAS_EVENTOS,
    MetricasConsolidadas,
    consolidar_eventos,
    salvar_csv_consolidado,
    salvar_json_consolidado,
    salvar_metricas_consolidadas,
)


def test_consolidar_eventos_todas_as_fontes():
    eventos, metricas = consolidar_eventos(
        paginas_sympla=1,
        incluir_sympla=True,
        incluir_geek=True,
        incluir_ccbb=True,
        incluir_culturais=True,
        incluir_tech_rpg=True,
        incluir_esportes=True,
        incluir_gastronomia=True,
        incluir_bilheteria_digital=True,
        incluir_turismo_civico=True,
        incluir_infantil_familia=True,
        incluir_ecoturismo=True,
        permitir_fallback=True,
    )

    assert len(eventos) > 0
    assert metricas.total_eventos_consolidados == len(eventos)
    assert set(metricas.fontes_executadas) == {
        "sympla",
        "geek_torneios",
        "ccbb_brasilia",
        "espacos_culturais",
        "tech_rpg_comunidades",
        "esportes_corridas",
        "gastronomia_feiras",
        "bilheteria_digital",
        "turismo_civico",
        "infantil_familia",
        "ecoturismo_natureza",
    }

    # Verifica se os prefixos ou fontes esperadas aparecem
    fontes = {ev["fonte"] for ev in eventos}
    assert any(f in fontes for f in ["sympla", "ticketsports", "central_corrida", "esportes_brasilia", "gastronomia_feiras_brasilia", "bilheteria_digital", "turismo_civico", "infantil_familia", "ecoturismo_natureza"])
    prefixos = {ev["id_evento"].split("-")[0] for ev in eventos if "-" in ev["id_evento"]}
    assert "GEEK" in prefixos
    assert "CCB" in prefixos
    assert "CUL" in prefixos
    assert "TEC" in prefixos
    assert "FEIRA" in prefixos or "FEST" in prefixos
    assert "bilheteria" in prefixos
    assert "civico" in prefixos
    assert "infantil" in prefixos
    assert "eco" in prefixos

    # Verifica o contrato canônico de colunas
    for ev in eventos:
        for col in COLUNAS_EVENTOS:
            assert col in ev


def test_consolidar_eventos_apenas_culturais_e_ccbb():
    eventos, metricas = consolidar_eventos(
        incluir_sympla=False,
        incluir_geek=False,
        incluir_ccbb=True,
        incluir_culturais=True,
        permitir_fallback=True,
    )

    assert len(eventos) >= 14
    assert "sympla" not in metricas.fontes_executadas
    assert "geek_torneios" not in metricas.fontes_executadas
    assert "ccbb_brasilia" in metricas.fontes_executadas
    assert "espacos_culturais" in metricas.fontes_executadas

    fontes = {ev["fonte"] for ev in eventos}
    assert "ccbb_brasilia" in fontes
    assert any(f in fontes for f in ["caixa_cultural", "renato_russo", "cine_brasilia", "shotgun_cena_indie"])


def test_consolidar_eventos_apenas_geek_e_ccbb():
    eventos, metricas = consolidar_eventos(
        incluir_sympla=False,
        incluir_geek=True,
        incluir_ccbb=True,
        permitir_fallback=True,
    )

    assert len(eventos) >= 10
    assert "sympla" not in metricas.fontes_executadas
    assert "geek_torneios" in metricas.fontes_executadas
    assert "ccbb_brasilia" in metricas.fontes_executadas

    fontes = {ev["fonte"] for ev in eventos}
    assert "sympla" not in fontes


def test_salvar_arquivos_consolidados_atomico(tmp_path: Path):
    eventos, metricas = consolidar_eventos(
        incluir_sympla=False,
        incluir_geek=True,
        incluir_ccbb=True,
        permitir_fallback=True,
    )

    csv_out = tmp_path / "consolidados.csv"
    json_out = tmp_path / "consolidados.json"
    met_out = tmp_path / "consolidados_met.json"

    salvar_csv_consolidado(eventos, destino=csv_out)
    salvar_json_consolidado(eventos, destino=json_out)
    salvar_metricas_consolidadas(metricas, destino=met_out)

    assert csv_out.exists()
    assert json_out.exists()
    assert met_out.exists()

    with open(csv_out, "r", encoding="utf-8-sig") as f:
        header = next(csv.reader(f))
        assert header == COLUNAS_EVENTOS

    with open(json_out, "r", encoding="utf-8") as f:
        dados = json.load(f)
        assert len(dados) == len(eventos)


def test_tolerancia_a_falha_parcial():
    """Se um coletor falhar de forma catastrófica, os outros devem continuar funcionando (RNF05)."""
    with patch(
        "dados.scraper.coletar_todos_eventos.coletar_eventos_ccbb_com_metricas",
        side_effect=RuntimeError("Falha de rede simulada no CCBB"),
    ):
        eventos, metricas = consolidar_eventos(
            incluir_sympla=False,
            incluir_geek=True,
            incluir_ccbb=True,
            permitir_fallback=True,
        )

        assert len(eventos) >= 5  # Geek ainda deve ser coletado
        assert "ccbb_brasilia" in metricas.detalhes_por_fonte
        assert "erro" in metricas.detalhes_por_fonte["ccbb_brasilia"]

