"""Testes unitários para validação e ingestão complementar via Overture Maps."""

from __future__ import annotations

from dados.scraper import validar_locais_overture as overture_mod


def test_mapear_categoria_overture_cobre_comercio_cultura_e_lazer():
    assert overture_mod.mapear_categoria_overture("fashion_and_apparel_store") == (
        "Compras e Lojas",
        "comercio",
        "moda_vestuario",
    )
    assert overture_mod.mapear_categoria_overture("museum") == (
        "Museus e Galerias",
        "cultura",
        "museu",
    )
    assert overture_mod.mapear_categoria_overture("park") == (
        "Parques e Natureza",
        "lazer",
        "parque",
    )
    assert overture_mod.mapear_categoria_overture("attorney_or_law_firm") is None


def test_normalizar_registro_overture_respeita_caixa_df_e_contrato():
    valido = overture_mod.normalizar_registro_overture(
        {
            "id": "ov-123",
            "nome": "Livraria Cultura DF",
            "categoria": "book_store",
            "lat": -15.7939,
            "lon": -47.8828,
        },
        coletado_em="2026-12-08T09:00:00-03:00",
    )
    assert valido is not None
    assert valido["id_evento"].startswith("OVR-")
    assert valido["fonte"] == "overture_places"
    assert valido["categoria_grupo"] == "comercio"
    assert valido["subcategoria"] == "livraria"

    fora_df = overture_mod.normalizar_registro_overture(
        {
            "id": "ov-fora",
            "nome": "Loja Luziânia",
            "categoria": "book_store",
            "lat": -16.25,
            "lon": -47.95,
        }
    )
    assert fora_df is None


def test_deduplicar_contra_existentes_remove_duplicata_proxima():
    existentes = [
        {"nome_evento": "Museu Nacional da República", "latitude": -15.7975, "longitude": -47.8781}
    ]
    candidatos = [
        {"id_evento": "OVR-1", "nome_evento": "Museu Nacional da Republica", "latitude": -15.7976, "longitude": -47.8782},
        {"id_evento": "OVR-2", "nome_evento": "Livraria Travessa", "latitude": -15.8100, "longitude": -47.8900},
    ]
    filtrados = overture_mod.deduplicar_contra_existentes(candidatos, existentes)
    assert [c["id_evento"] for c in filtrados] == ["OVR-2"]


def test_classificar_confianca_local():
    assert overture_mod.classificar_confianca_local(match_overture=True, confianca_overture=0.85, ano_osm=2015) == "confirmado"
    assert overture_mod.classificar_confianca_local(match_overture=False, confianca_overture=0.0, ano_osm=2025) == "confirmado"
    assert overture_mod.classificar_confianca_local(match_overture=False, confianca_overture=0.0, ano_osm=2018) == "suspeito"
    assert overture_mod.classificar_confianca_local(match_overture=False, confianca_overture=0.0, ano_osm=2022) == "atencao"

