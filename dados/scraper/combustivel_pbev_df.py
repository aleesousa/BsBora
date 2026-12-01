"""Base de Eficiência Energética (PBE Veicular - Inmetro) e Preço de Combustível no DF (ANP).

Fornece consumo real em km/L por categoria de veículo (ciclo urbano e rodoviário)
e preço médio de referência no Distrito Federal (em centavos) para o módulo de Transporte.
"""

from __future__ import annotations

from typing import Literal

CategoriaVeiculo = Literal["hatch_compacto", "sedan_medio", "suv_compacto", "moto"]
TipoCombustivel = Literal["gasolina", "etanol"]

# Médias representativas do Programa Brasileiro de Etiquetagem Veicular (PBEV / Inmetro)
TABELA_PBEV_KM_POR_LITRO: dict[str, dict[str, dict[str, float]]] = {
    "hatch_compacto": {
        "gasolina": {"urbano": 13.2, "rodoviario": 15.4},
        "etanol": {"urbano": 9.2, "rodoviario": 10.8},
    },
    "sedan_medio": {
        "gasolina": {"urbano": 11.5, "rodoviario": 14.1},
        "etanol": {"urbano": 8.0, "rodoviario": 9.8},
    },
    "suv_compacto": {
        "gasolina": {"urbano": 10.8, "rodoviario": 13.1},
        "etanol": {"urbano": 7.5, "rodoviario": 9.2},
    },
    "moto": {
        "gasolina": {"urbano": 35.0, "rodoviario": 38.0},
        "etanol": {"urbano": 24.5, "rodoviario": 26.6},
    },
}

# Preço médio semanal de referência da ANP para Brasília / DF (em centavos por litro)
PRECO_MEDIO_ANP_DF_CENTAVOS: dict[str, int] = {
    "gasolina": 619,  # R$ 6,19/L
    "etanol": 429,    # R$ 4,29/L
}


def obter_consumo_pbev_km_l(
    categoria_veiculo: str = "hatch_compacto",
    combustivel: str = "gasolina",
    distancia_ida_km: float = 10.0,
) -> float:
    """Retorna o consumo (km/L) segundo o PBEV/Inmetro.

    Para trajetos curtos (<= 15 km ida), usa ciclo urbano; para trajetos entre RAs
    (> 15 km ida), usa ciclo misto (60% urbano + 40% rodoviário).
    """
    cat = TABELA_PBEV_KM_POR_LITRO.get(categoria_veiculo, TABELA_PBEV_KM_POR_LITRO["hatch_compacto"])
    dados = cat.get(combustivel, cat["gasolina"])
    urbano = dados["urbano"]
    rodoviario = dados["rodoviario"]
    if distancia_ida_km <= 15.0:
        return urbano
    return round((0.6 * urbano) + (0.4 * rodoviario), 2)


def obter_preco_combustivel_df_centavos(combustivel: str = "gasolina") -> int:
    """Retorna o preço médio de referência da ANP para o DF em centavos."""
    return PRECO_MEDIO_ANP_DF_CENTAVOS.get(combustivel, PRECO_MEDIO_ANP_DF_CENTAVOS["gasolina"])


def estimar_custo_combustivel_centavos(
    distancia_ida_km: float,
    *,
    categoria_veiculo: str = "hatch_compacto",
    combustivel: str = "gasolina",
    preco_litro_centavos: int | None = None,
) -> tuple[int, float, int]:
    """Calcula custo (ida e volta) em centavos, km/L efetivo e preço/L usado."""
    km_l = obter_consumo_pbev_km_l(categoria_veiculo, combustivel, distancia_ida_km)
    preco = preco_litro_centavos if preco_litro_centavos is not None else obter_preco_combustivel_df_centavos(combustivel)
    distancia_total = max(0.0, float(distancia_ida_km)) * 2.0
    litros = distancia_total / km_l
    custo = round(litros * preco)
    return custo, km_l, preco

