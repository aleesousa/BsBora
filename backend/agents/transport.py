import math
import requests
import urllib.parse
import datetime
import time

# ==========================================
# MELHORIA DE PERFORMANCE: CACHE DE COORDENADAS
# Evita buscar o mesmo endereço várias vezes na API do Nominatim
# ==========================================
_CACHE_COORDENADAS = {}

# ==========================================
# 1. CONEXÃO COM API DE MAPAS (Nominatim + OSRM)
# ==========================================
def obter_coordenadas(endereco):
    """Transforma um endereço em Latitude e Longitude usando OpenStreetMap."""
    
    # Verifica se o endereço já está no cache (resposta instantânea)
    if endereco in _CACHE_COORDENADAS:
        return _CACHE_COORDENADAS[endereco]

    busca = urllib.parse.quote(f"{endereco}, DF, Brasil")
    url = f"https://nominatim.openstreetmap.org/search?q={busca}&format=json&limit=1"
    headers = {"User-Agent": "BSBora-Academic-Project/1.0"}
    
    max_tentativas = 3
    for tentativa in range(max_tentativas):
        try:
            time.sleep(1.1) # Respeitar limite de 1 req/s do Nominatim
            resposta = requests.get(url, headers=headers, timeout=20)
            resposta.raise_for_status()
            dados = resposta.json()
            
            if not dados:
                raise Exception("Endereço não encontrado.")
                
            # Salva no cache antes de retornar
            resultado_coordenada = f"{dados[0]['lon']},{dados[0]['lat']}"
            _CACHE_COORDENADAS[endereco] = resultado_coordenada
            return resultado_coordenada
            
        except requests.exceptions.RequestException as e:
            if tentativa == max_tentativas - 1:
                raise Exception(f"Falha na Geocodificação após {max_tentativas} tentativas.")
            print(f"   [Aviso] Nominatim demorou. Tentando novamente ({tentativa + 1}/{max_tentativas})...")
            time.sleep(2)

def _coordenadas_validas_df(coord):
    """Retorna (lat, lon) se a coordenada for válida e estiver dentro do DF; caso contrário None."""
    if not isinstance(coord, (tuple, list)) or len(coord) != 2:
        return None
    lat_raw, lon_raw = coord[0], coord[1]
    if lat_raw is None or lon_raw is None or isinstance(lat_raw, bool) or isinstance(lon_raw, bool):
        return None
    try:
        lat = float(lat_raw)
        lon = float(lon_raw)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(lat) and math.isfinite(lon)):
        return None
    if -16.5 <= lat <= -15.3 and -48.5 <= lon <= -47.1:
        return (lat, lon)
    return None


def buscar_rota_api(origem, destino, coord_destino=None, *, coord_origem=None):
    """Busca distância e tempo reais usando a API OSRM (gratuita)."""
    # CORREÇÃO DE PRIVACIDADE: Removido os nomes de origem/destino do print
    print("   [OSRM] Calculando rota...")
    
    try:
        coord_orig_valida = _coordenadas_validas_df(coord_origem)
        if coord_orig_valida is not None:
            coord_orig_str = f"{coord_orig_valida[1]},{coord_orig_valida[0]}"
        else:
            coord_orig_str = obter_coordenadas(origem)

        coord_dest_valida = _coordenadas_validas_df(coord_destino)
        if coord_dest_valida is not None:
            coord_dest_str = f"{coord_dest_valida[1]},{coord_dest_valida[0]}"
        else:
            coord_dest_str = obter_coordenadas(destino)
    except Exception as e:
        raise Exception(str(e))

    url = f"https://router.project-osrm.org/route/v1/driving/{coord_orig_str};{coord_dest_str}?overview=false"
    
    max_tentativas = 3
    for tentativa in range(max_tentativas):
        try:
            resposta = requests.get(url, timeout=20) 
            resposta.raise_for_status()
            dados = resposta.json()
            
            if dados.get("code") != "Ok":
                raise Exception("Não foi possível calcular a rota.")
                
            rota = dados["routes"][0]
            return round(rota["distance"] / 1000, 2), round(rota["duration"] / 60, 0)
            
        except requests.exceptions.RequestException as e:
            if tentativa == max_tentativas - 1:
                raise Exception(f"Erro na API de Rotas após {max_tentativas} tentativas.")
            print(f"   [Aviso] API OSRM demorou. Tentando novamente ({tentativa + 1}/{max_tentativas})...")
            time.sleep(2)

# ==========================================
# 2. REGRAS DETERMINÍSTICAS (A sua matemática)
# ==========================================
def calcular_onibus(pessoas, is_gratis):
    """
    Tarifa de ônibus: R$ 12,00 por pessoa (ida e volta).
    Aos domingos e feriados, é grátis (Programa Vai de Graça).
    """
    if is_gratis:
        return 0
    return 1200 * pessoas # R$ 12,00 por pessoa (ida + volta)

def _custo_combustivel_por_veiculo(distancia_ida_km, categoria, combustivel, preco_litro_centavos, consumo_fallback):
    """Calcula ida e volta por veículo, com referências fixas se a base falhar."""
    try:
        from dados.scraper.combustivel_pbev_df import estimar_custo_combustivel_centavos

        custo, _, _ = estimar_custo_combustivel_centavos(
            distancia_ida_km, categoria_veiculo=categoria, combustivel=combustivel,
            preco_litro_centavos=preco_litro_centavos,
        )
        return custo
    except Exception:
        return round((distancia_ida_km * 2 / consumo_fallback) * 650)


def calcular_carro(distancia_ida_km, pessoas, categoria_veiculo="hatch_compacto",
                   combustivel="gasolina", preco_litro_centavos=None):
    custo_por_carro = _custo_combustivel_por_veiculo(
        distancia_ida_km, categoria_veiculo, combustivel, preco_litro_centavos, consumo_fallback=10,
    )
    return custo_por_carro * math.ceil(pessoas / 5)


def calcular_moto(distancia_ida_km, pessoas, combustivel="gasolina", preco_litro_centavos=None):
    custo_por_moto = _custo_combustivel_por_veiculo(
        distancia_ida_km, "moto", combustivel, preco_litro_centavos, consumo_fallback=30,
    )
    return custo_por_moto * math.ceil(pessoas / 2)

def calcular_uber(distancia_ida_km, pessoas):
    qtd_carros = math.ceil(pessoas / 4)
    distancia_total = distancia_ida_km * 2
    custo_uma_corrida = 500 + (round(distancia_total) * 200)
    return custo_uma_corrida * qtd_carros

# ==========================================
# 3. FUNÇÃO PRINCIPAL
# ==========================================
def verificar_gratuidade(data_str):
    """Verifica se é domingo ou feriado."""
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

def calcular_transporte(meio_de_transporte, pessoas, origem, destino, data_viagem, coord_destino=None, *, coord_origem=None):
    """Estima o custo de ida e volta em centavos para o grupo. Distância e tempo são de ida."""
    if not origem or str(origem).strip() == "":
        return {"erro": "Origem não informada. Por favor, diga de onde você está saindo."}

    coord_destino_valida = _coordenadas_validas_df(coord_destino)
    usou_coord_destino = coord_destino_valida is not None

    if (not destino or str(destino).strip() == "") and not usou_coord_destino:
        return {"erro": "Destino não encontrado. Não foi possível localizar o endereço no cartaz ou no catálogo."}

    try:
        coordenadas = {nome: valor for nome, valor in (
            ("coord_origem", coord_origem), ("coord_destino", coord_destino),
        ) if valor is not None}
        distancia_ida_km, tempo_min = buscar_rota_api(origem, destino, **coordenadas)
    except Exception as e:
        return {"erro": str(e)}

    is_gratis = verificar_gratuidade(data_viagem)

    if meio_de_transporte == "onibus":
        custo_centavos = calcular_onibus(pessoas, is_gratis)
        aviso = "Tempo estimado baseado em rotas de carro."
    elif meio_de_transporte == "carro":
        custo_centavos = calcular_carro(distancia_ida_km, pessoas)
        aviso = None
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
        "tempo_estimado_min": int(tempo_min), # Esse é o tempo SÓ DE IDA
        "custo_total_centavos": custo_centavos,
        "gratuidade_aplicada": is_gratis,
        "is_estimativa": True,
        "destino_origem": "coordenadas" if usou_coord_destino else "texto",
        "destino_por_coordenadas": usou_coord_destino,
        "aviso_interface": "O custo é uma estimativa baseada na rota e em valores de referência."
    }
    if aviso:
        resultado["aviso"] = aviso
    
    return resultado

# ==========================================
# 4. TESTES LOCAIS
# ==========================================
if __name__ == "__main__":
    print("--- INICIANDO TESTES REAIS DO AGENTE DE TRANSPORTE (V4 - Com Cache) ---")
    
    # Teste 1: Carro normal
    res1 = calcular_transporte("carro", 2, "Taguatinga", "Plano Piloto", "2026-11-19")
    print(f"Teste Carro: {res1}\n")
    
    # Teste 2: Ônibus Feriado
    res2 = calcular_transporte("onibus", 2, "Ceilândia", "Plano Piloto", "2026-11-20")
    print(f"Teste Ônibus Feriado: {res2}\n")
    
    # Teste 3: Origem Ausente
    res3 = calcular_transporte("uber", 2, "", "Plano Piloto", "2026-11-19")
    print(f"Teste Origem Ausente: {res3}\n")
    
    # Teste 4: Destino Ausente
    res4 = calcular_transporte("carro", 2, "Taguatinga", "", "2026-11-19")
    print(f"Teste Destino Ausente: {res4}\n")

    # NOVO Teste 5: Ônibus em dia útil (Deve dar 1200 centavos = R$ 12,00)
    res5 = calcular_transporte("onibus", 1, "Ceilândia", "Plano Piloto", "2026-11-24")
    print(f"Teste Ônibus Dia Útil (1 pessoa): {res5}\n")
    
    # NOVO Teste 6: Simulando o cache (Deve ser instantâneo e imprimir "Calculando rota..." mas sem esperar o sleep)
    print("--- Testando o Cache (2ª chamada Taguatinga) ---")
    res6 = calcular_transporte("carro", 2, "Taguatinga", "Plano Piloto", "2026-11-19")
    print(f"Teste Cache: {res6}\n")
