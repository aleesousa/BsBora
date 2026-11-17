
import math

def calcular_onibus(pessoas, is_domingo_ou_feriado):
    """
    RF27 e RF54: Calcula o custo de ônibus/metrô.
    Se for domingo ou feriado, é R$ 0. Se não, R$ 5,50 por pessoa.
    """
    if is_domingo_ou_feriado:
        return 0.0
    return 5.50 * pessoas

def calcular_carro(distancia_km, pessoas):
    """
    RF32 e RF35: Calcula o custo de carro a combustão.
    Consumo: 10 km/l. Gasolina: R$ 6,50. Capacidade: 5 pessoas por carro.
    """
    qtd_carros = math.ceil(pessoas / 5)
    custo_combustivel = (distancia_km / 10) * 6.50
    return custo_combustivel * qtd_carros

def calcular_moto(distancia_km, pessoas):
    """
    RF34 e RF35: Calcula o custo de moto.
    Consumo: 30 km/l. Gasolina: R$ 6,50. Capacidade: 2 pessoas por moto.
    """
    qtd_motos = math.ceil(pessoas / 2)
    custo_combustivel = (distancia_km / 30) * 6.50
    return custo_combustivel * qtd_motos

def calcular_uber(distancia_km, pessoas):
    """
    RF29: Calcula o custo de aplicativo (Uber).
    Tarifa base: R$ 5,00. Valor por km: R$ 2,00. Capacidade: 4 pessoas por carro.
    """
    qtd_carros = math.ceil(pessoas / 4)
    custo_uma_corrida = 5.00 + (distancia_km * 2.00)
    return custo_uma_corrida * qtd_carros

def calcular_transporte(meio_de_transporte, pessoas, distancia_km, is_domingo_ou_feriado):
    """
    Função principal que o Orquestrador vai chamar.
    Ela direciona para a regra de cálculo correta.
    """
    if meio_de_transporte == "onibus":
        return calcular_onibus(pessoas, is_domingo_ou_feriado)
    elif meio_de_transporte == "carro":
        return calcular_carro(distancia_km, pessoas)
    elif meio_de_transporte == "moto":
        return calcular_moto(distancia_km, pessoas)
    elif meio_de_transporte == "uber":
        return calcular_uber(distancia_km, pessoas)
    else:
        return {"erro": "Meio de transporte não suportado"}
