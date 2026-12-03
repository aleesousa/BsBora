"""Testes unitários para o Orquestrador Unificado de Eventos (dados/scraper/coletar_todos_eventos.py)."""

import csv
import json
from pathlib import Path
from unittest.mock import patch
import urllib.request

import httpx
import pytest

from dados.scraper.coletar_todos_eventos import (
    COLUNAS_EVENTOS,
    MetricasConsolidadas,
    consolidar_eventos,
    salvar_csv_consolidado,
    salvar_json_consolidado,
    salvar_metricas_consolidadas,
)


@pytest.fixture(autouse=True)
def _desabilitar_rede_externa_em_unitarios(monkeypatch):
    """Evita que os testes do orquestrador travem esperando sites externos (ex.: CCBB/Geek/Overpass)."""

    def _erro_rede(*args, **kwargs):
        raise httpx.ConnectError("Rede externa bloqueada nos testes unitários do orquestrador")

    monkeypatch.setattr(httpx.Client, "get", _erro_rede)
    monkeypatch.setattr(httpx.Client, "post", _erro_rede)
    monkeypatch.setattr(httpx, "get", _erro_rede)
    monkeypatch.setattr(httpx, "post", _erro_rede)
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **kw: (_ for _ in ()).throw(OSError("offline")))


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
        incluir_bares=True,
        incluir_osm=False,
        incluir_agenda_df=True,
        incluir_grandes_shows=True,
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
        "bares_vida_noturna",
        "agenda_cultural_df",
        "grandes_shows_df",
    }
    assert all(ev.get("fonte") != "osm_overpass" for ev in eventos)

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
    assert "BAR" in prefixos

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
    from types import SimpleNamespace

    geek_evs = [
        {"id_evento": f"GEEK-{i}", "fonte": "geek_torneios", "nome_evento": f"Torneio Geek {i}", "data_inicio": "2099-12-10", "local_nome": "Asa Sul"}
        for i in range(6)
    ]
    ccbb_evs = [
        {"id_evento": f"CCB-{i}", "fonte": "ccbb_brasilia", "nome_evento": f"Exposição CCBB {i}", "data_inicio": "2099-12-10", "local_nome": "CCBB Brasília"}
        for i in range(5)
    ]
    met_fake = SimpleNamespace(to_dict=lambda: {"eventos_validos": 5, "usou_fallback": False})

    with (
        patch("dados.scraper.coletar_todos_eventos.coletar_eventos_geek_com_metricas", return_value=(geek_evs, met_fake)),
        patch("dados.scraper.coletar_todos_eventos.coletar_eventos_ccbb_com_metricas", return_value=(ccbb_evs, met_fake)),
    ):
        eventos, metricas = consolidar_eventos(
            incluir_sympla=False,
            incluir_geek=True,
            incluir_ccbb=True,
            permitir_fallback=True,
        )

    assert len(eventos) >= 11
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


def test_deduplicacao_canonica_cross_source():
    """Valida se dois eventos iguais de fontes diferentes são unificados com prioridade para a oficial."""
    from dados.scraper.coletar_todos_eventos import _processar_lote_fonte, gerar_chave_canonica

    hoje = "2026-11-24"
    ev_sympla = {
        "id_evento": "SMP-9999",
        "fonte": "sympla",
        "nome_evento": "Exposição Arte Ancestral",
        "data_inicio": "2026-11-28",
        "data_fim": "2026-11-28",
        "local_nome": "Centro Cultural Banco do Brasil - CCBB",
        "url_evento": "https://sympla.com.br/arte-ancestral",
    }
    ev_ccbb = {
        "id_evento": "CCB-001",
        "fonte": "ccbb_brasilia",
        "nome_evento": "Exposição de Arte Ancestral",
        "data_inicio": "2026-11-28",
        "data_fim": "2026-11-28",
        "local_nome": "CCBB Brasília",
        "url_evento": "https://ccbb.com.br/brasilia/arte-ancestral",
    }

    eventos_map = {}
    chaves_map = {}
    metricas = MetricasConsolidadas()

    # Primeiro insere sympla
    _processar_lote_fonte([ev_sympla], eventos_map, chaves_map, metricas, hoje)
    assert len(eventos_map) == 1
    assert "SMP-9999" in eventos_map

    # Em seguida insere ccbb (prioridade mais alta)
    _processar_lote_fonte([ev_ccbb], eventos_map, chaves_map, metricas, hoje)
    assert len(eventos_map) == 1
    assert "CCB-001" in eventos_map
    assert metricas.total_duplicatas_removidas == 1

    consolidado = eventos_map["CCB-001"]
    assert consolidado["fonte"] == "ccbb_brasilia"
    assert "https://sympla.com.br/arte-ancestral" in consolidado.get("urls_secundarias", [])


def test_filtro_eventos_vencidos():
    """Eventos com data_fim ou data_inicio anterior à data de corte são sumariamente descartados."""
    from dados.scraper.coletar_todos_eventos import _processar_lote_fonte

    hoje = "2026-11-24"
    ev_passado = {
        "id_evento": "SMP-OLD",
        "fonte": "sympla",
        "nome_evento": "Festival Passado",
        "data_inicio": "2026-11-10",
        "data_fim": "2026-11-12",
        "local_nome": "Parque da Cidade",
    }
    ev_futuro = {
        "id_evento": "SMP-FUTURE",
        "fonte": "sympla",
        "nome_evento": "Festival Futuro",
        "data_inicio": "2026-11-28",
        "data_fim": "2026-11-29",
        "local_nome": "Parque da Cidade",
    }

    eventos_map = {}
    chaves_map = {}
    metricas = MetricasConsolidadas()

    _processar_lote_fonte([ev_passado, ev_futuro], eventos_map, chaves_map, metricas, hoje)

    assert len(eventos_map) == 1
    assert "SMP-FUTURE" in eventos_map
    assert "SMP-OLD" not in eventos_map
    assert metricas.total_descartados_vencidos == 1


def test_gerar_alertas_operacionais():
    """Valida se o monitoramento operacional gera alertas adequados."""
    from dados.scraper.coletar_todos_eventos import gerar_alertas_operacionais

    metricas = MetricasConsolidadas()
    metricas.detalhes_por_fonte = {
        "sympla": {"eventos_validos": 10, "usou_fallback": True, "idade_snapshot_dias": 8},
        "geek_torneios": {"eventos_validos": 0},
    }
    eventos = [
        {"id_evento": "E1", "nome_evento": "Sem Data", "data_inicio": ""},
    ]

    alertas = gerar_alertas_operacionais(metricas, eventos)
    assert any("excede 7 dias" in a for a in alertas)
    assert any("retornou 0 eventos" in a for a in alertas)
    assert any("sem 'data_inicio'" in a for a in alertas)

