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


def test_classificacao_gastronomia_lojas_e_divisao_por_categorias(tmp_path: Path):
    elementos = [
        {"type": "node", "id": 10, "lat": -15.79, "lon": -47.88, "tags": {"name": "Bar do Cerrado", "amenity": "bar"}},
        {"type": "node", "id": 11, "lat": -15.79, "lon": -47.89, "tags": {"name": "Café da Quadra", "amenity": "cafe", "opening_hours": "Mo-Sa 08:00-19:30"}},
        {"type": "node", "id": 12, "lat": -15.80, "lon": -47.90, "tags": {"name": "Dom Bosco", "amenity": "restaurant", "cuisine": "pizza"}},
        {"type": "node", "id": 13, "lat": -15.81, "lon": -47.91, "tags": {"name": "Burger BSB", "amenity": "fast_food", "cuisine": "burger"}},
        {"type": "node", "id": 14, "lat": -15.82, "lon": -47.92, "tags": {"name": "Restaurante Mangai", "amenity": "restaurant", "cuisine": "regional"}},
        {"type": "node", "id": 15, "lat": -15.83, "lon": -47.93, "tags": {"name": "ParkShopping", "shop": "mall"}},
        {"type": "node", "id": 16, "lat": -15.78, "lon": -47.88, "tags": {"name": "Livraria Leitura", "shop": "books"}},
        {"type": "node", "id": 17, "lat": -15.79, "lon": -47.87, "tags": {"name": "Museu Nacional", "tourism": "museum"}},
    ]
    normalizados = [
        osm_overpass_locais.normalizar_elemento_osm(
            el, data_iso="2026-11-28", dia_semana="sábado", coletado_em="2026-11-27T19:00:00-03:00"
        )
        for el in elementos
    ]
    assert all(ev is not None for ev in normalizados)

    por_nome = {ev["nome_evento"]: ev for ev in normalizados if ev}
    assert por_nome["Bar do Cerrado"]["categoria_grupo"] == "gastronomia"
    assert por_nome["Bar do Cerrado"]["subcategoria"] == "bar"
    assert por_nome["Café da Quadra"]["subcategoria"] == "cafeteria"
    assert por_nome["Café da Quadra"]["hora_inicio"] == "08:00"
    assert por_nome["Café da Quadra"]["hora_fim"] == "19:30"
    assert por_nome["Dom Bosco"]["subcategoria"] == "pizzaria"
    assert por_nome["Burger BSB"]["subcategoria"] == "fast_food"
    assert por_nome["Restaurante Mangai"]["subcategoria"] == "restaurante"
    assert por_nome["ParkShopping"]["categoria_grupo"] == "lojas"
    assert por_nome["ParkShopping"]["subcategoria"] == "shopping"
    assert por_nome["Livraria Leitura"]["subcategoria"] == "livraria_papelaria"
    assert por_nome["Museu Nacional"]["categoria_grupo"] == "cultura"
    assert por_nome["Museu Nacional"]["subcategoria"] == "museu_galeria"

    pasta = tmp_path / "osm_categorias"
    agrupado = tmp_path / "osm_por_categoria.json"
    resumo = osm_overpass_locais.salvar_osm_por_categorias(normalizados, pasta_saida=pasta, arquivo_agrupado=agrupado)

    assert agrupado.is_file()
    dados_agrupados = json.loads(agrupado.read_text(encoding="utf-8"))
    assert set(dados_agrupados["categorias"]["gastronomia"].keys()) == {"bar", "cafeteria", "pizzaria", "fast_food", "restaurante"}
    assert set(dados_agrupados["categorias"]["lojas"].keys()) == {"shopping", "livraria_papelaria"}
    assert resumo["resumo"]["gastronomia"]["pizzaria"] == 1

    # Garante CSV dividido sem linhas em branco extras no Windows
    pizzaria_csv = pasta / "gastronomia" / "pizzaria.csv"
    assert pizzaria_csv.is_file()
    linhas = pizzaria_csv.read_text(encoding="utf-8-sig").splitlines()
    assert len(linhas) == 2


def test_normaliza_meia_noite_24h_e_preco_desconhecido():
    bar_24h = {
        "type": "node",
        "id": 991,
        "lat": -15.79,
        "lon": -47.88,
        "tags": {
            "name": "Bar Meia Noite",
            "amenity": "bar",
            "opening_hours": "Tu-Su 18:00-24:00",
        },
    }
    parque = {
        "type": "way",
        "id": 992,
        "center": {"lat": -15.80, "lon": -47.90},
        "tags": {
            "name": "Parque Gratuito DF",
            "leisure": "park",
        },
    }
    ev_bar = osm_overpass_locais.normalizar_elemento_osm(
        bar_24h, data_iso="2026-12-05", dia_semana="sábado", coletado_em="2026-12-02T21:00:00-03:00"
    )
    ev_parque = osm_overpass_locais.normalizar_elemento_osm(
        parque, data_iso="2026-12-05", dia_semana="sábado", coletado_em="2026-12-02T21:00:00-03:00"
    )
    assert ev_bar is not None and ev_parque is not None
    assert ev_bar["hora_inicio"] == "18:00"
    assert ev_bar["hora_fim"] == "23:59"
    assert ev_bar["gratuito"] is False
    assert ev_bar["preco_minimo"] is None
    assert ev_parque["gratuito"] is True
    assert ev_parque["preco_minimo"] == 0.0


def test_preserva_filiais_mesmo_nome_e_enderecos_diferentes(monkeypatch):
    elementos = [
        {
            "type": "node",
            "id": 1001,
            "lat": -15.8390,
            "lon": -48.0230,
            "tags": {"name": "Coco Bambu", "amenity": "restaurant", "addr:street": "Av. das Castanheiras", "addr:suburb": "Águas Claras"},
        },
        {
            "type": "node",
            "id": 1002,
            "lat": -15.8250,
            "lon": -47.8750,
            "tags": {"name": "Coco Bambu", "amenity": "restaurant", "addr:street": "SCES Trecho 2", "addr:suburb": "Asa Sul"},
        },
        {
            "type": "node",
            "id": 1003,
            "lat": -15.8251,
            "lon": -47.8751,
            "tags": {"name": "Coco Bambu", "amenity": "restaurant", "addr:street": "SCES Trecho 2", "addr:suburb": "Asa Sul"},
        },
    ]
    monkeypatch.setattr(osm_overpass_locais, "consultar_overpass_df", lambda: elementos)
    evs, met = osm_overpass_locais.coletar_eventos_osm_com_metricas(permitir_fallback=False)
    assert len(evs) == 2
    assert {e["id_evento"] for e in evs} == {"OSM-node-1001", "OSM-node-1002"}
    assert met.total_duplicatas == 1


def test_snapshot_preenche_grupo_subcategoria_e_main_falha_sem_sync(monkeypatch, tmp_path: Path):
    snap = tmp_path / "dados" / "scraper" / "eventos_osm_brasilia.json"
    snap.parent.mkdir(parents=True)
    snap.write_text(
        json.dumps([{"id_evento": "OSM-node-555", "nome_evento": "Pizzaria Snapshot", "osm_tag": "amenity=restaurant", "cuisine": "pizza"}]),
        encoding="utf-8",
    )
    monkeypatch.setattr(osm_overpass_locais, "ROOT", tmp_path)
    monkeypatch.setattr(
        osm_overpass_locais,
        "consultar_overpass_df",
        lambda: (_ for _ in ()).throw(RuntimeError("Timeout Overpass")),
    )
    evs, _ = osm_overpass_locais.coletar_eventos_osm_com_metricas(permitir_fallback=True)
    assert len(evs) == 1
    assert evs[0]["categoria_grupo"] == "gastronomia"
    assert evs[0]["subcategoria"] == "pizzaria"

    # main() deve retornar código != 0 quando a sincronização com Supabase falhar
    monkeypatch.setattr(osm_overpass_locais, "sincronizar_supabase_osm", lambda evs: (_ for _ in ()).throw(RuntimeError("Falha Supabase")))
    monkeypatch.setattr(osm_overpass_locais, "salvar_csv_osm", lambda evs: tmp_path / "out.csv")
    monkeypatch.setattr(osm_overpass_locais, "salvar_json_osm", lambda evs: tmp_path / "out.json")
    monkeypatch.setattr(osm_overpass_locais, "salvar_osm_por_categorias", lambda evs: {"pasta_categorias": tmp_path, "resumo": {}})
    monkeypatch.setattr("sys.argv", ["osm_overpass_locais"])
    assert osm_overpass_locais.main() == 1


def test_fallback_snapshot_real_preserva_categorias(monkeypatch):
    """Simula falha do Overpass usando o snapshot real do repositório e valida categorias preservadas."""
    monkeypatch.setattr(
        osm_overpass_locais,
        "consultar_overpass_df",
        lambda: (_ for _ in ()).throw(RuntimeError("Timeout Overpass")),
    )
    evs, met = osm_overpass_locais.coletar_eventos_osm_com_metricas(permitir_fallback=True)
    assert met.usou_fallback is True
    assert len(evs) == 120
    assert all(e.get("categoria_grupo") and e.get("subcategoria") for e in evs)
    bares = [e for e in evs if e.get("subcategoria") == "bar"]
    assert len(bares) >= 100
    assert any(e.get("subcategoria") == "cinema" for e in evs)
    assert any(e.get("subcategoria") == "teatro" for e in evs)


