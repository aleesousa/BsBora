"""Testes unitários para o cálculo de consumo (PBEV/Inmetro) e preço ANP DF."""

from __future__ import annotations

import pytest

from dados.scraper.combustivel_pbev_df import (
    PRECO_MEDIO_ANP_DF_CENTAVOS,
    TABELA_PBEV_KM_POR_LITRO,
    estimar_custo_combustivel_centavos,
    obter_consumo_pbev_km_l,
)


@pytest.mark.parametrize("categoria,urbano,rodoviario,misto", [
    ("hatch_compacto", 13.2, 15.4, 14.08),
    ("moto", 35.0, 38.0, 36.2),
])
def test_pbev_consumo_urbano_vs_misto(monkeypatch, categoria, urbano, rodoviario, misto):
    monkeypatch.setitem(TABELA_PBEV_KM_POR_LITRO[categoria], "gasolina",
                        {"urbano": urbano, "rodoviario": rodoviario})
    assert obter_consumo_pbev_km_l(categoria, "gasolina", distancia_ida_km=15.0) == urbano
    assert obter_consumo_pbev_km_l(categoria, "gasolina", distancia_ida_km=15.01) == misto


@pytest.mark.parametrize("preco_informado,preco_usado,custo", [
    (None, 619, 1238),
    (650, 650, 1300),
])
def test_estimativa_usa_preco_de_referencia_ou_preco_informado(monkeypatch, preco_informado, preco_usado, custo):
    monkeypatch.setitem(PRECO_MEDIO_ANP_DF_CENTAVOS, "gasolina", 619)
    monkeypatch.setitem(TABELA_PBEV_KM_POR_LITRO["hatch_compacto"], "gasolina",
                        {"urbano": 13.2, "rodoviario": 15.4})
    # São 26,4 km de ida e volta e exatamente 2 litros de gasolina.
    assert estimar_custo_combustivel_centavos(13.2, preco_litro_centavos=preco_informado) == (custo, 13.2, preco_usado)
