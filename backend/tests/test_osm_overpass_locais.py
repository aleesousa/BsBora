"""Testes unitários para o Coletor Overpass API / OpenStreetMap (dados/scraper/osm_overpass_locais.py)."""

from __future__ import annotations

import json
from pathlib import Path

from dados.scraper import osm_overpass_locais
from dados.scraper._common import COLUNAS_EVENTOS


def test_normalizar_elemento_osm_e_contrato_canonico():
    el = {
        "type": "way",
        "id": 123456,
        "center": {"lat": -15.8394, "lon": -48.0235},
        "tags": {
            "name": "Bar Exemplo Águas Claras",
            "amenity": "bar",
            "addr:street": "Avenida das Araucárias",
            "addr:suburb": "Águas Claras",
        },
    }
    ev = osm_overpass_locais.normalizar_elemento_osm(
        el,
        data_iso="2026-11-28",
        dia_semana="sábado",
        coletado_em="2026-11-26T10:45:00-03:00",
    )
    assert ev is not None
    for col in COLUNAS_EVENTOS:
        assert col in ev
    assert ev["id_evento"] == "OSM-way-123456"
    assert ev["fonte"] == "osm_overpass"
    assert ev["categoria"] == "Bares, Pubs e Vida Noturna"
    assert ev["regiao_administrativa"] == "Águas Claras"
    assert ev["url_evento"] == "https://www.openstreetmap.org/way/123456"


def test_coletar_eventos_osm_live_mockado_e_fallback(monkeypatch, tmp_path: Path):
    elementos_mock = [
        {"type": "node", "id": 1, "lat": -15.79, "lon": -47.88, "tags": {"name": "Café Central BSB", "amenity": "cafe"}},
        {"type": "node", "id": 2, "lat": -15.80, "lon": -47.90, "tags": {"name": "Parque Urbano BSB", "leisure": "park"}},
        {"type": "node", "id": 3, "lat": -23.55, "lon": -46.63, "tags": {"name": "Bar Fora do DF", "amenity": "bar"}},
    ]
    monkeypatch.setattr(osm_overpass_locais, "consultar_overpass_df", lambda: elementos_mock)
    evs, met = osm_overpass_locais.coletar_eventos_osm_com_metricas(limite=10)
    assert len(evs) == 2
    assert met.sucesso_rede is True
    assert met.usou_fallback is False
    assert met.quantidade_descartados == 1

    # Fallback quando rede falha
    monkeypatch.setattr(
        osm_overpass_locais,
        "consultar_overpass_df",
        lambda: (_ for _ in ()).throw(RuntimeError("Timeout Overpass")),
    )
    evs_fb, met_fb = osm_overpass_locais.coletar_eventos_osm_com_metricas(permitir_fallback=True, limite=10)
    assert len(evs_fb) >= 1
    assert met_fb.usou_fallback is True
    assert met_fb.origem_tipo == "snapshot"

    # Persistência atômica
    p_json = osm_overpass_locais.salvar_json_osm(evs, tmp_path / "osm.json")
    assert p_json.is_file()
    assert len(json.loads(p_json.read_text(encoding="utf-8"))) == 2

