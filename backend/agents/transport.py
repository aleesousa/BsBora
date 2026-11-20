import math
import requests
import re
import urllib.parse
import datetime
import time

# ==========================================
# 1. CONEXÃO COM API DE MAPAS (Nominatim + OSRM)
# ==========================================
class EnderecoNaoEncontrado(LookupError):
    pass


def obter_coordenadas(endereco, *, exigir_local=False):
    """Transforma um endereço em Latitude e Longitude usando OpenStreetMap."""
    endereco = re.sub(r"\s*(?:,|-)\s*(?:DF|Distrito Federal)(?:\s*,\s*Brasil)?\s*$", "", endereco, flags=re.I)
    busca = urllib.parse.quote(f"{endereco}, DF, Brasil")
    url = f"https://nominatim.openstreetmap.org/search?q={busca}&format=json&limit=1"
    headers = {"User-Agent": "BSBora-Academic-Project/1.0"}
    
    max_tentativas = 3
    for tentativa in range(max_tentativas):
        try:
            time.sleep(1.1) # Respeitar limite de 1 req/s do Nominatim
            # Aumentei o timeout para 20 segundos
            resposta = requests.get(url, headers=headers, timeout=20)
            resposta.raise_for_status()
            dados = resposta.json()
            
            if not dados or (exigir_local and dados[0].get("type") == "administrative"):
                raise EnderecoNaoEncontrado(f"Endereço não encontrado: {endereco}")
                
            return f"{dados[0]['lon']},{dados[0]['lat']}"
            
        except requests.exceptions.RequestException as e:
            if tentativa == max_tentativas - 1:
                raise Exception(f"Falha na Geocodificação após {max_tentativas} tentativas: {e}")
            
            print(f"   [Aviso] Nominatim demorou. Tentando novamente ({tentativa + 1}/{max_tentativas})...")
            time.sleep(2)

def coordenadas_destino(destino: str | tuple[str, ...]) -> str:
    if isinstance(destino, str):
        return obter_coordenadas(destino)
    for consulta in destino:
        try:
            return obter_coordenadas(consulta, exigir_local=True)
        except EnderecoNaoEncontrado:
            continue
    raise EnderecoNaoEncontrado(f"Destino não encontrado no mapa: {destino[0]}")


def buscar_rota_api(origem, destino):
    """Estima a distância e o tempo da rota de carro pelo OSRM."""
    coord_origem = obter_coordenadas(origem)
    coord_destino = coordenadas_destino(destino)
    
    url = f"https://router.project-osrm.org/route/v1/driving/{coord_origem};{coord_destino}?overview=false"
    
    max_tentativas = 3
    for tentativa in range(max_tentativas):
        try:
            # Aumentei o timeout para 20 segundos
            resposta = requests.get(url, timeout=20) 
            resposta.raise_for_status()
            dados = resposta.json()
            
            if dados.get("code") != "Ok":
                raise Exception("Não foi possível calcular a rota.")
                
            rota = dados["routes"][0]
            return round(rota["distance"] / 1000, 2), round(rota["duration"] / 60, 0)
            
        except requests.exceptions.RequestException as e:
            if tentativa == max_tentativas - 1:
                # Se for a última tentativa e ainda der erro, aí sim avisa o usuário
                raise Exception(f"Erro na API de Rotas após {max_tentativas} tentativas: {e}")
            
            # Se não for a última, avisa que vai tentar de novo
            print(f"   [Aviso] API OSRM demorou. Tentando novamente ({tentativa + 1}/{max_tentativas})...")
            time.sleep(2) # Espera 2 segundos antes de tentar de novo

# ==========================================
# 2. REGRAS DETERMINÍSTICAS (A sua matemática)
# ==========================================
def calcular_onibus(pessoas, is_gratis):
    if is_gratis:
        return 0
    return 550 * pessoas # R$ 5,50

def calcular_carro(distancia_ida_km, pessoas):
    qtd_carros = math.ceil(pessoas / 5)
    distancia_total = distancia_ida_km * 2 # T-05: Ida e Volta
    custo_por_carro = round((distancia_total / 10) * 650)
    return custo_por_carro * qtd_carros

def calcular_moto(distancia_ida_km, pessoas):
    qtd_motos = math.ceil(pessoas / 2)
    distancia_total = distancia_ida_km * 2
    custo_por_moto = round((distancia_total / 30) * 650)
    return custo_por_moto * qtd_motos

def calcular_uber(distancia_ida_km, pessoas):
    qtd_carros = math.ceil(pessoas / 4)
    distancia_total = distancia_ida_km * 2
    custo_uma_corrida = 500 + (round(distancia_total) * 200)
    return custo_uma_corrida * qtd_carros

# ==========================================
# 3. FUNÇÃO PRINCIPAL (Chamada pelo Orquestrador)
# ==========================================
def verificar_gratuidade(data_str):
    """T-06: Verifica se é domingo ou feriado."""
    try:
        data = datetime.datetime.strptime(data_str, "%Y-%m-%d").date()
    except ValueError:
        return False

    if data.weekday() == 6: # Domingo
        return True
    
    feriados = ["2026-11-20", "2026-12-25", "2027-01-01"] 
    if data_str in feriados:
        return True
        
    return False

def calcular_transporte(meio_de_transporte, pessoas, origem, destino, data_viagem):
    try:
        distancia_ida_km, tempo_min = buscar_rota_api(origem, destino)
    except Exception as e:
        return {"erro": str(e)}

    is_gratis = verificar_gratuidade(data_viagem)

    if meio_de_transporte == "onibus":
        custo_centavos = calcular_onibus(pessoas, is_gratis)
        aviso = "Tempo estimado baseado em rotas de carro."
    elif meio_de_transporte == "carro":
        custo_centavos = calcular_carro(distancia_ida_km, pessoas)
        aviso = "Tempo estimado pelo OSRM, sem trânsito em tempo real."
    elif meio_de_transporte == "moto":
        custo_centavos = calcular_moto(distancia_ida_km, pessoas)
        aviso = None
    elif meio_de_transporte == "uber":
        custo_centavos = calcular_uber(distancia_ida_km, pessoas)
        aviso = None
    else:
        return {"erro": "Meio de transporte não suportado"}

    resultado = {
        "meio": meio_de_transporte,
        "distancia_ida_km": distancia_ida_km,
        "tempo_estimado_min": int(tempo_min),
        "custo_total_centavos": custo_centavos,
        "gratuidade_aplicada": is_gratis,
        "aviso": aviso
    }
    
    if not aviso:
        del resultado["aviso"]
        
    return resultado

# ==========================================
# 4. TESTES LOCAIS
# ==========================================
if __name__ == "__main__":
    print("--- INICIANDO TESTES REAIS DO AGENTE DE TRANSPORTE (V2) ---")
    
    # Teste 1: Carro num dia útil (19/11/2026)
    res1 = calcular_transporte("carro", 2, "Taguatinga", "Plano Piloto", "2026-11-19")
    print(f"Teste Carro: {res1}\n")
    
    # Teste 2: Ônibus no Domingo (22/11/2026)
    res2 = calcular_transporte("onibus", 2, "Ceilândia", "Plano Piloto", "2026-11-22")
    print(f"Teste Ônibus Domingo: {res2}\n")
    
    # Teste 3: Ônibus no Feriado (20/11/2026 - Zumbi dos Palmares)
    res3 = calcular_transporte("onibus", 2, "Ceilândia", "Plano Piloto", "2026-11-20")
    print(f"Teste Ônibus Feriado: {res3}\n")
