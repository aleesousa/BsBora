import math
import requests
import urllib.parse

# ==========================================
# 1. CONEXÃO COM API DE MAPAS (Nominatim + OSRM)
# ==========================================
def obter_coordenadas(endereco):
    """Transforma um endereço em Latitude e Longitude usando OpenStreetMap."""
    busca = urllib.parse.quote(f"{endereco}, DF, Brasil")
    url = f"https://nominatim.openstreetmap.org/search?q={busca}&format=json&limit=1"
    headers = {"User-Agent": "BSBora-Academic-Project/1.0"}
    
    resposta = requests.get(url, headers=headers, timeout=10)
    dados = resposta.json()
    
    if not dados:
        raise Exception(f"Endereço não encontrado: {endereco}")
        
    return f"{dados[0]['lon']},{dados[0]['lat']}"

def buscar_rota_api(origem, destino):
    """Busca distância e tempo reais usando a API OSRM (gratuita, sem chave)."""
    print(f"   [OSRM] Calculando rota de '{origem}' para '{destino}'...")
    
    try:
        coord_origem = obter_coordenadas(origem)
        coord_destino = obter_coordenadas(destino)
    except Exception as e:
        raise Exception(f"Erro ao buscar coordenadas: {e}")
    
    url = f"http://router.project-osrm.org/route/v1/driving/{coord_origem};{coord_destino}?overview=false"
    
    try:
        resposta = requests.get(url, timeout=10)
        dados = resposta.json()
        
        if dados.get("code") != "Ok":
            raise Exception("Erro ao calcular rota na OSRM.")
            
        rota = dados["routes"][0]
        return round(rota["distance"] / 1000, 2), round(rota["duration"] / 60, 0)
    except Exception as e:
        raise Exception(f"Falha na comunicação com a API de rotas: {e}")

# ==========================================
# 2. REGRAS DETERMINÍSTICAS (A sua matemática)
# ==========================================
def calcular_onibus(pessoas, is_domingo_ou_feriado):
    if is_domingo_ou_feriado:
        return 0.0
    return 5.50 * pessoas

def calcular_carro(distancia_km, pessoas):
    qtd_carros = math.ceil(pessoas / 5)
    custo_combustivel = (distancia_km / 10) * 6.50
    return custo_combustivel * qtd_carros

def calcular_moto(distancia_km, pessoas):
    qtd_motos = math.ceil(pessoas / 2)
    custo_combustivel = (distancia_km / 30) * 6.50
    return custo_combustivel * qtd_motos

def calcular_uber(distancia_km, pessoas):
    qtd_carros = math.ceil(pessoas / 4)
    custo_uma_corrida = 5.00 + (distancia_km * 2.00)
    return custo_uma_corrida * qtd_carros

# ==========================================
# 3. FUNÇÃO PRINCIPAL (Chamada pelo Orquestrador)
# ==========================================
def calcular_transporte(meio_de_transporte, pessoas, origem, destino, is_domingo_ou_feriado):
    try:
        distancia_km, tempo_min = buscar_rota_api(origem, destino)
    except Exception as e:
        return {"erro": str(e)}

    if meio_de_transporte == "onibus":
        custo = calcular_onibus(pessoas, is_domingo_ou_feriado)
    elif meio_de_transporte == "carro":
        custo = calcular_carro(distancia_km, pessoas)
    elif meio_de_transporte == "moto":
        custo = calcular_moto(distancia_km, pessoas)
    elif meio_de_transporte == "uber":
        custo = calcular_uber(distancia_km, pessoas)
    else:
        return {"erro": "Meio de transporte não suportado"}

    return {
        "meio": meio_de_transporte,
        "distancia_km": distancia_km,
        "tempo_estimado_min": int(tempo_min),
        "custo_total_brl": round(custo, 2)
    }

# ==========================================
# 4. TESTES LOCAIS
# ==========================================
if __name__ == "__main__":
    print("--- INICIANDO TESTES REAIS DO AGENTE DE TRANSPORTE ---")
    
    # Teste 1: Carro de Taguatinga ao Plano Piloto
    resultado1 = calcular_transporte("carro", 2, "Taguatinga", "Plano Piloto", False)
    print(f"Teste Carro: {resultado1}\n")
    
    # Teste 2: Ônibus de Ceilândia ao Plano Piloto no Domingo
    resultado2 = calcular_transporte("onibus", 2, "Ceilândia", "Plano Piloto", True)
    print(f"Teste Ônibus Domingo: {resultado2}\n")