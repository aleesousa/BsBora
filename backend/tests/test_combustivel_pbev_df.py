"""Testes unitários para o cálculo de consumo (PBEV/Inmetro) e preço ANP DF."""

from __future__ import annotations

from backend.agents.transport import calcular_carro, calcular_moto
from dados.scraper.combustivel_pbev_df import (
    estimar_custo_combustivel_centavos,
    obter_consumo_pbev_km_l,
    obter_preco_combustivel_df_centavos,
)


def test_pbev_consumo_urbano_vs_misto():
    urbano = obter_consumo_pbev_km_l("hatch_compacto", "gasolina", distancia_ida_km=10.0)
    misto = obter_consumo_pbev_km_l("hatch_compacto", "gasolina", distancia_ida_km=25.0)
    assert urbano == 13.2
    assert misto > urbano


def test_estimar_custo_combustivel_e_integracao_transport():
    preco_gas = obter_preco_combustivel_df_centavos("gasolina")
    assert preco_gas > 0

    custo, km_l, preco = estimar_custo_combustivel_centavos(13.2, categoria_veiculo="hatch_compacto", combustivel="gasolina")
    assert km_l == 13.2
    assert preco == preco_gas
    assert custo == round((26.4 / 13.2) * preco_gas)

    # Integração com calcular_carro e calcular_moto (preço fixo de R$ 6,50 / 10 km/L no carro)
    assert calcular_carro(13.2, 2) == round((26.4 / 10) * 650)
    assert calcular_carro(13.2, 6) == calcular_carro(13.2, 2) * 2
    assert calcular_moto(10.0, 2) < calcular_carro(10.0, 2)

