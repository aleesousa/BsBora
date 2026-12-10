"""Ferramenta e Inteligência de Clima (Open-Meteo + Climatologia INMET DF) para o BSBora.

Funcionalidades:
1. Previsão diária e por turno (manhã, tarde, noite) via Open-Meteo para as 37 RAs do DF (até 16 dias).
2. Normal Climatológica Oficial do INMET de Brasília (1991–2020) para planejamento mensal
   (além de 16 dias) e proteção preventiva ("safe-by-default") caso a API externa esteja indisponível.
3. Avaliação Climática da Rota Completa (Origem -> RA Intermediária no Corredor -> Destino),
   alertando sobre tempestades no trajeto e protegendo deslocamentos sensíveis (como moto e ônibus).
4. Resolução exata das 37 RAs sem colisão de prefixos, validação estrita de séries e cache com TTL.
"""

from collections.abc import Iterable
import asyncio
from datetime import date
import logging
import math
import re
import time
from typing import Literal
import unicodedata
from weakref import WeakKeyDictionary

import httpx

from ..contracts import Period, today_local
from .contracts import WeatherForecast

logger = logging.getLogger(__name__)

# Janela máxima documentada pela API gratuita da Open-Meteo (em dias a partir de hoje)
MAX_FORECAST_DAYS = 16

# Tempo de vida (TTL) do cache em memória por (região_canônica, data, turno) em segundos (15 min)
WEATHER_CACHE_TTL_SECONDS = 900.0

# Coordenadas geográficas das 37 Regiões Administrativas do DF (centroide aproximado)
# Fonte de base: CODEPLAN / IPEDF — Georreferenciamento do Distrito Federal
RA_COORDINATES: dict[str, tuple[float, float]] = {
    "plano piloto": (-15.7975, -47.8919),
    "aguas claras": (-15.8398, -48.0267),
    "arniqueira": (-15.8650, -48.0280),
    "brazlandia": (-15.6694, -48.2003),
    "candangolandia": (-15.8503, -47.9511),
    "ceilandia": (-15.8178, -48.1097),
    "cruzeiro": (-15.7925, -47.9372),
    "fercal": (-15.5975, -47.8761),
    "gama": (-16.0178, -48.0647),
    "guara": (-15.8236, -47.9806),
    "itapoa": (-15.7483, -47.7694),
    "jardim botanico": (-15.8756, -47.8250),
    "lago norte": (-15.7333, -47.8500),
    "lago sul": (-15.8450, -47.8719),
    "nucleo bandeirante": (-15.8708, -47.9678),
    "paranoa": (-15.7725, -47.7761),
    "park way": (-15.8900, -47.9500),
    "planaltina": (-15.6200, -47.6500),
    "recanto das emas": (-15.9083, -48.0722),
    "riacho fundo": (-15.8822, -48.0167),
    "riacho fundo ii": (-15.9056, -48.0389),
    "samambaia": (-15.8744, -48.0872),
    "santa maria": (-16.0189, -47.9944),
    "sao sebastiao": (-15.9050, -47.7722),
    "scia/estrutural": (-15.7861, -47.9939),
    "sia": (-15.8111, -47.9556),
    "sobradinho": (-15.6547, -47.7942),
    "sobradinho ii": (-15.6289, -47.8181),
    "sol nascente/por do sol": (-15.8250, -48.1300),
    "sudoeste/octogonal": (-15.7981, -47.9250),
    "taguatinga": (-15.8333, -48.0567),
    "varjao": (-15.7167, -47.8806),
    "vicente pires": (-15.8056, -48.0333),
    "arapoanga": (-15.6350, -47.6050),
    "agua quente": (-15.9800, -48.2100),
    "26 de setembro": (-15.7889, -48.0650),
    "ponte alta": (-15.9889, -48.1028),
}

# Nome oficial de exibição de cada uma das 37 RAs
RA_CANONICAL_NAMES: dict[str, str] = {
    "plano piloto": "Plano Piloto",
    "aguas claras": "Águas Claras",
    "arniqueira": "Arniqueira",
    "brazlandia": "Brazlândia",
    "candangolandia": "Candangolândia",
    "ceilandia": "Ceilândia",
    "cruzeiro": "Cruzeiro",
    "fercal": "Fercal",
    "gama": "Gama",
    "guara": "Guará",
    "itapoa": "Itapoã",
    "jardim botanico": "Jardim Botânico",
    "lago norte": "Lago Norte",
    "lago sul": "Lago Sul",
    "nucleo bandeirante": "Núcleo Bandeirante",
    "paranoa": "Paranoá",
    "park way": "Park Way",
    "planaltina": "Planaltina",
    "recanto das emas": "Recanto das Emas",
    "riacho fundo": "Riacho Fundo",
    "riacho fundo ii": "Riacho Fundo II",
    "samambaia": "Samambaia",
    "santa maria": "Santa Maria",
    "sao sebastiao": "São Sebastião",
    "scia/estrutural": "SCIA/Estrutural",
    "sia": "SIA",
    "sobradinho": "Sobradinho",
    "sobradinho ii": "Sobradinho II",
    "sol nascente/por do sol": "Sol Nascente/Pôr do Sol",
    "sudoeste/octogonal": "Sudoeste/Octogonal",
    "taguatinga": "Taguatinga",
    "varjao": "Varjão",
    "vicente pires": "Vicente Pires",
    "arapoanga": "Arapoanga",
    "agua quente": "Água Quente",
    "26 de setembro": "26 de Setembro",
    "ponte alta": "Ponte Alta",
}

# Mapeamento oficial de códigos numéricos e algarismos romanos (RA-I a RA-XXXVII)
RA_NUMBER_TO_KEY: dict[str, str] = {
    "1": "plano piloto", "i": "plano piloto",
    "2": "gama", "ii": "gama",
    "3": "taguatinga", "iii": "taguatinga",
    "4": "brazlandia", "iv": "brazlandia",
    "5": "sobradinho", "v": "sobradinho",
    "6": "planaltina", "vi": "planaltina",
    "7": "paranoa", "vii": "paranoa",
    "8": "nucleo bandeirante", "viii": "nucleo bandeirante",
    "9": "ceilandia", "ix": "ceilandia",
    "10": "guara", "x": "guara",
    "11": "cruzeiro", "xi": "cruzeiro",
    "12": "samambaia", "xii": "samambaia",
    "13": "santa maria", "xiii": "santa maria",
    "14": "sao sebastiao", "xiv": "sao sebastiao",
    "15": "recanto das emas", "xv": "recanto das emas",
    "16": "lago sul", "xvi": "lago sul",
    "17": "riacho fundo", "xvii": "riacho fundo",
    "18": "lago norte", "xviii": "lago norte",
    "19": "candangolandia", "xix": "candangolandia",
    "20": "aguas claras", "xx": "aguas claras",
    "21": "riacho fundo ii", "xxi": "riacho fundo ii",
    "22": "sudoeste/octogonal", "xxii": "sudoeste/octogonal",
    "23": "varjao", "xxiii": "varjao",
    "24": "park way", "xxiv": "park way",
    "25": "scia/estrutural", "xxv": "scia/estrutural",
    "26": "sobradinho ii", "xxvi": "sobradinho ii",
    "27": "jardim botanico", "xxvii": "jardim botanico",
    "28": "itapoa", "xxviii": "itapoa",
    "29": "sia", "xxix": "sia",
    "30": "vicente pires", "xxx": "vicente pires",
    "31": "fercal", "xxxi": "fercal",
    "32": "sol nascente/por do sol", "xxxii": "sol nascente/por do sol",
    "33": "arniqueira", "xxxiii": "arniqueira",
    "34": "arapoanga", "xxxiv": "arapoanga",
    "35": "agua quente", "xxxv": "agua quente",
    "36": "26 de setembro", "xxxvi": "26 de setembro",
    "37": "ponte alta", "xxxvii": "ponte alta",
}

# Aliases conhecidos para evitar colisões por prefixo (ex.: Sobradinho I vs. II, Riacho Fundo I vs. II)
RA_ALIASES: dict[str, str] = {
    "brasilia": "plano piloto",
    "asa sul": "plano piloto",
    "asa norte": "plano piloto",
    "esplanada": "plano piloto",
    "esplanada dos ministerios": "plano piloto",
    "sobradinho i": "sobradinho",
    "sobradinho 1": "sobradinho",
    "sobradinho 2": "sobradinho ii",
    "riacho fundo i": "riacho fundo",
    "riacho fundo 1": "riacho fundo",
    "riacho fundo 2": "riacho fundo ii",
    "scia": "scia/estrutural",
    "estrutural": "scia/estrutural",
    "cidade estrutural": "scia/estrutural",
    "scia estrutural": "scia/estrutural",
    "sudoeste": "sudoeste/octogonal",
    "octogonal": "sudoeste/octogonal",
    "sudoeste octogonal": "sudoeste/octogonal",
    "sol nascente": "sol nascente/por do sol",
    "por do sol": "sol nascente/por do sol",
    "sol nascente por do sol": "sol nascente/por do sol",
    "ponte alta do gama": "ponte alta",
    "vinte e seis de setembro": "26 de setembro",
}

# Coordenada padrão de Brasília (Plano Piloto / Centro)
DEFAULT_DF_COORDINATES = (-15.7975, -47.8919)

# Normal Climatológica Oficial do INMET para Brasília - DF (Estação 83377, série 1991-2020)
# Usada para planejamento mensal além de 16 dias e como contingência preventiva quando a API falha.
INMET_BRASILIA_CLIMATOLOGY: dict[int, dict[str, object]] = {
    1: {"mes": "janeiro", "estacao": "Chuvosa (Verão)", "precip_mensal_mm": 206.0, "dias_chuva": 19, "prob_diaria_pct": 61, "temp_min": 17.9, "temp_max": 27.3, "chove_sazonal": True},
    2: {"mes": "fevereiro", "estacao": "Chuvosa (Verão)", "precip_mensal_mm": 179.5, "dias_chuva": 16, "prob_diaria_pct": 57, "temp_min": 18.0, "temp_max": 27.7, "chove_sazonal": True},
    3: {"mes": "março", "estacao": "Chuvosa", "precip_mensal_mm": 216.2, "dias_chuva": 17, "prob_diaria_pct": 55, "temp_min": 18.0, "temp_max": 27.4, "chove_sazonal": True},
    4: {"mes": "abril", "estacao": "Transição (Outono)", "precip_mensal_mm": 133.4, "dias_chuva": 10, "prob_diaria_pct": 33, "temp_min": 17.2, "temp_max": 27.1, "chove_sazonal": False},
    5: {"mes": "maio", "estacao": "Seca", "precip_mensal_mm": 26.9, "dias_chuva": 3, "prob_diaria_pct": 10, "temp_min": 15.0, "temp_max": 26.3, "chove_sazonal": False},
    6: {"mes": "junho", "estacao": "Seca", "precip_mensal_mm": 4.9, "dias_chuva": 1, "prob_diaria_pct": 3, "temp_min": 13.6, "temp_max": 25.6, "chove_sazonal": False},
    7: {"mes": "julho", "estacao": "Seca Severa", "precip_mensal_mm": 1.8, "dias_chuva": 1, "prob_diaria_pct": 3, "temp_min": 13.4, "temp_max": 26.1, "chove_sazonal": False},
    8: {"mes": "agosto", "estacao": "Seca Severa", "precip_mensal_mm": 15.5, "dias_chuva": 2, "prob_diaria_pct": 6, "temp_min": 15.1, "temp_max": 28.3, "chove_sazonal": False},
    9: {"mes": "setembro", "estacao": "Transição Seca-Chuva", "precip_mensal_mm": 43.6, "dias_chuva": 5, "prob_diaria_pct": 17, "temp_min": 17.2, "temp_max": 29.7, "chove_sazonal": False},
    10: {"mes": "outubro", "estacao": "Transição Chuvosa", "precip_mensal_mm": 142.8, "dias_chuva": 13, "prob_diaria_pct": 42, "temp_min": 18.2, "temp_max": 29.0, "chove_sazonal": False},
    11: {"mes": "novembro", "estacao": "Chuvosa", "precip_mensal_mm": 253.1, "dias_chuva": 20, "prob_diaria_pct": 67, "temp_min": 18.1, "temp_max": 27.0, "chove_sazonal": True},
    12: {"mes": "dezembro", "estacao": "Chuvosa (Verão)", "precip_mensal_mm": 241.5, "dias_chuva": 21, "prob_diaria_pct": 68, "temp_min": 18.1, "temp_max": 26.9, "chove_sazonal": True},
}

# Descrições padronizadas dos códigos WMO (World Meteorological Organization)
WMO_WEATHER_CODES: dict[int, tuple[str, bool]] = {
    0: ("Céu limpo", False),
    1: ("Predominantemente limpo", False),
    2: ("Parcialmente nublado", False),
    3: ("Nublado", False),
    45: ("Nevoeiro", False),
    48: ("Nevoeiro com formação de gelo", False),
    51: ("Garoa leve", True),
    53: ("Garoa moderada", True),
    55: ("Garoa densa", True),
    56: ("Garoa congelante leve", True),
    57: ("Garoa congelante densa", True),
    61: ("Chuva fraca", True),
    63: ("Chuva moderada", True),
    65: ("Chuva forte", True),
    66: ("Chuva congelante", True),
    67: ("Chuva congelante forte", True),
    71: ("Queda de neve fraca", True),
    73: ("Queda de neve moderada", True),
    75: ("Queda de neve forte", True),
    77: ("Grãos de neve", True),
    80: ("Pancadas de chuva fracas", True),
    81: ("Pancadas de chuva moderadas", True),
    82: ("Pancadas de chuva violentas", True),
    85: ("Pancadas de neve fracas", True),
    86: ("Pancadas de neve fortes", True),
    95: ("Tempestade com trovoadas", True),
    96: ("Tempestade com granizo leve", True),
    99: ("Tempestade com granizo forte", True),
}

SHIFT_HOURS: dict[str, tuple[int, ...]] = {
    "manha": (6, 7, 8, 9, 10, 11),
    "tarde": (12, 13, 14, 15, 16, 17),
    "noite": (18, 19, 20, 21, 22, 23),
}

SHIFT_LABELS: dict[str, str] = {
    "manha": "manhã",
    "tarde": "tarde",
    "noite": "noite",
}

# Cada cliente mantém suas previsões enquanto existir. Chamadas sem cliente usam o cache padrão.
_WeatherCache = dict[tuple[str, str, str], tuple[float, WeatherForecast]]
_WEATHER_CACHE: _WeatherCache = {}
_WEATHER_CACHE_BY_CLIENT: WeakKeyDictionary[httpx.AsyncClient, _WeatherCache] = WeakKeyDictionary()


def clear_weather_cache() -> None:
    """Limpa o cache em memória de previsões meteorológicas."""
    _WEATHER_CACHE.clear()
    _WEATHER_CACHE_BY_CLIENT.clear()


def get_inmet_monthly_reference(data_consulta: date) -> dict[str, object]:
    """Retorna os dados da Normal Climatológica Oficial do INMET de Brasília para o mês da data."""
    return dict(INMET_BRASILIA_CLIMATOLOGY[data_consulta.month])


def _build_inmet_seasonal_note(data_consulta: date, *, motivo: Literal["planejamento_mensal", "contingencia_api"]) -> tuple[str, bool, str]:
    """Gera nota explicativa e recomendação preventiva baseada na série histórica do INMET DF."""
    ref = get_inmet_monthly_reference(data_consulta)
    mes = str(ref["mes"])
    estacao = str(ref["estacao"])
    prob = int(ref["prob_diaria_pct"])
    mm = float(ref["precip_mensal_mm"])
    chove_sazonal = bool(ref["chove_sazonal"])

    if motivo == "planejamento_mensal":
        orientacao = (
            "Por segurança, priorizamos opções cobertas ou Plano B e recomendamos revalidar a previsão 7 dias antes."
            if chove_sazonal
            else "Período historicamente favorável para atividades ao ar livre no DF (atenção à hidratação)."
        )
        nota = (
            f"Referência Sazonal INMET Brasília ({mes} — estação {estacao}): "
            f"média histórica de {mm:.0f} mm/mês (~{prob}% de chance diária de chuva). {orientacao}"
        )
    else:
        orientacao = (
            "Como medida preventiva na estação chuvosa do DF, priorizamos opções cobertas."
            if chove_sazonal
            else "Na estação seca do DF a probabilidade histórica de chuva é baixa."
        )
        nota = (
            f"Referência Sazonal INMET Brasília ({mes} — estação {estacao}, ~{prob}% de frequência histórica de chuva). "
            f"{orientacao}"
        )
    return (nota, chove_sazonal, estacao)


def normalize_ra_name(name: str | None) -> str:
    """Normaliza nome da Região Administrativa removendo acentos, hífens e espaços extras."""
    if not name:
        return ""
    normalized = unicodedata.normalize("NFKD", name.casefold().strip())
    cleaned = "".join(c for c in normalized if not unicodedata.combining(c))
    cleaned = re.sub(r"[-_/(),.;:]+", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def resolve_ra(ra_name: str | None) -> tuple[str, str, tuple[float, float], bool]:
    """Resolve uma string de região para (chave_canonica, nome_exibicao, (lat, lon), usou_fallback).

    Evita colisões por prefixo (ex.: 'RA Sobradinho II' jamais colide com 'Sobradinho',
    e 'RA-XXXVII' jamais colide com 'RA-XXXVI').
    """
    norm = normalize_ra_name(ra_name)
    if not norm or norm in ("nao informada", "nao informado", "desconhecida", "desconhecido", "df"):
        return ("plano piloto", "Brasília (DF)", DEFAULT_DF_COORDINATES, True)

    # 1. Correspondência direta ou com barra original (ex.: "scia/estrutural")
    raw_lower = unicodedata.normalize("NFKD", (ra_name or "").casefold().strip())
    raw_clean = re.sub(r"\s+", " ", "".join(c for c in raw_lower if not unicodedata.combining(c))).strip()
    if raw_clean in RA_COORDINATES:
        return (raw_clean, RA_CANONICAL_NAMES[raw_clean], RA_COORDINATES[raw_clean], False)
    if norm in RA_COORDINATES:
        return (norm, RA_CANONICAL_NAMES[norm], RA_COORDINATES[norm], False)
    if norm in RA_ALIASES:
        target = RA_ALIASES[norm]
        return (target, RA_CANONICAL_NAMES[target], RA_COORDINATES[target], False)

    # 2. Código oficial RA-<número> ou RA-<romano> (ex.: "RA-36", "RA 37", "RA-XXVI", "RA V")
    code_match = re.fullmatch(r"(?:ra\s+)?0*([1-9]|[12]\d|3[0-7]|[ivxlcdm]+)", norm)
    if code_match:
        token = code_match.group(1)
        if token in RA_NUMBER_TO_KEY:
            target = RA_NUMBER_TO_KEY[token]
            return (target, RA_CANONICAL_NAMES[target], RA_COORDINATES[target], False)

    # 3. Remoção de prefixo "ra " ou "regiao administrativa " seguido de nome ou alias
    stripped = re.sub(r"^(?:regiao\s+administrativa\s+(?:de\s+|do\s+|da\s+)?|ra\s+)", "", norm).strip()
    if stripped in RA_COORDINATES:
        return (stripped, RA_CANONICAL_NAMES[stripped], RA_COORDINATES[stripped], False)
    if stripped in RA_ALIASES:
        target = RA_ALIASES[stripped]
        return (target, RA_CANONICAL_NAMES[target], RA_COORDINATES[target], False)

    # 4. Busca por código RA embutido com fronteira de palavra exata (ex.: "Passeio na RA-36")
    embedded_code = re.search(r"\bra\s+0*([1-9]|[12]\d|3[0-7]|[ivxlcdm]+)\b", norm)
    if embedded_code:
        token = embedded_code.group(1)
        if token in RA_NUMBER_TO_KEY:
            target = RA_NUMBER_TO_KEY[token]
            return (target, RA_CANONICAL_NAMES[target], RA_COORDINATES[target], False)

    # 5. Busca por nome/alias com fronteira de palavra, ordenando das chaves MAIS LONGAS para as mais curtas
    candidates_map: dict[str, str] = {**{k: k for k in RA_COORDINATES}, **RA_ALIASES}
    for pattern_key in sorted(candidates_map.keys(), key=len, reverse=True):
        norm_pattern = normalize_ra_name(pattern_key)
        if not norm_pattern:
            continue
        if norm_pattern in ("sobradinho", "riacho fundo"):
            regex = rf"\b{re.escape(norm_pattern)}\b(?!\s*(?:ii|2)\b)"
        else:
            regex = rf"\b{re.escape(norm_pattern)}\b"
        if re.search(regex, norm):
            target = candidates_map[pattern_key]
            return (target, RA_CANONICAL_NAMES[target], RA_COORDINATES[target], False)

    # 6. Região desconhecida: fallback explícito para o centro de Brasília (Plano Piloto)
    display = (ra_name or "").strip() or "Brasília (DF)"
    return ("plano piloto", display, DEFAULT_DF_COORDINATES, True)


def get_ra_coordinates(ra_name: str | None) -> tuple[float, float]:
    """Retorna latitude e longitude de uma RA do DF com fallback para Brasília Centro."""
    return resolve_ra(ra_name)[2]


def find_nearest_ra_by_coords(lat: float, lon: float, *, exclude_keys: set[str] | None = None) -> str:
    """Encontra a Região Administrativa do DF mais próxima de uma coordenada (lat, lon) da rota OSRM."""
    excluidos = exclude_keys or set()
    melhor_key = "plano piloto"
    menor_dist = float("inf")
    for ra_key, (rlat, rlon) in RA_COORDINATES.items():
        if ra_key in excluidos:
            continue
        d = math.hypot(rlat - lat, rlon - lon)
        if d < menor_dist:
            menor_dist = d
            melhor_key = ra_key
    return RA_CANONICAL_NAMES[melhor_key]


# Corredores rodoviários reais do DF usados pelo OSRM (evita cruzar o Lago Paranoá ou o Parque Nacional em linha reta)
_EIXO_OESTE = {"ceilandia", "sol nascente/por do sol", "taguatinga", "aguas claras", "vicente pires", "samambaia", "arniqueira"}
_EIXO_CENTRO = {"plano piloto", "cruzeiro", "sudoeste/octogonal", "lago norte"}
_EIXO_SUL = {"gama", "santa maria", "ponte alta", "agua quente"}
_EIXO_NORTE = {"planaltina", "arapoanga", "fercal", "sobradinho ii"}
_EIXO_LESTE = {"paranoa", "itapoa", "sao sebastiao"}
_EIXO_NOROESTE = {"brazlandia", "26 de setembro"}


def find_intermediate_route_ra(
    origem: str | None,
    destino: str | None,
    *,
    via_coords: tuple[float, float] | None = None,
) -> str | None:
    """Identifica a Região Administrativa que fica no corredor viário real entre origem e destino.

    1. Se o Agente de Transporte (OSRM) fornecer uma coordenada intermediária da via (`via_coords`),
       mapeia diretamente para a RA correspondente.
    2. Caso contrário, utiliza os corredores rodoviários reais do DF (EPTG, EPNB/BR-060, EPIA/BR-040,
       BR-020, Estrutural/DF-095 e Ponte JK/EPDB), evitando linhas retas sobre o Lago Paranoá ou o
       Parque Nacional de Brasília, com fallback para o corredor geométrico.
    """
    key_orig, _, (lat1, lon1), fb_orig = resolve_ra(origem)
    key_dest, _, (lat2, lon2), fb_dest = resolve_ra(destino)
    if fb_orig or fb_dest or key_orig == key_dest:
        return None

    if via_coords is not None:
        vlat, vlon = via_coords
        if math.isfinite(vlat) and math.isfinite(vlon):
            return find_nearest_ra_by_coords(vlat, vlon, exclude_keys={key_orig, key_dest})

    pares = {key_orig, key_dest}

    # Regras de corredores rodoviários reais do DF (OSRM)
    if (key_orig in _EIXO_OESTE and key_dest in _EIXO_CENTRO) or (key_dest in _EIXO_OESTE and key_orig in _EIXO_CENTRO):
        return "Guará"  # Corredor EPTG / Estrada Parque Taguatinga
    if (key_orig in _EIXO_OESTE and key_dest in _EIXO_SUL) or (key_dest in _EIXO_OESTE and key_orig in _EIXO_SUL):
        return "Riacho Fundo II"  # Corredor EPNB / BR-060 / Recanto das Emas
    if (key_orig in _EIXO_CENTRO and key_dest in _EIXO_SUL) or (key_dest in _EIXO_CENTRO and key_orig in _EIXO_SUL):
        return "Park Way"  # Corredor EPIA Sul / BR-040
    if (key_orig in _EIXO_NORTE and key_dest in (_EIXO_CENTRO | _EIXO_OESTE | _EIXO_SUL)) or (
        key_dest in _EIXO_NORTE and key_orig in (_EIXO_CENTRO | _EIXO_OESTE | _EIXO_SUL)
    ):
        if "sobradinho" not in pares:
            return "Sobradinho"  # Corredor BR-020
    if (key_orig in _EIXO_NOROESTE and key_dest in (_EIXO_CENTRO | _EIXO_NORTE | _EIXO_LESTE)) or (
        key_dest in _EIXO_NOROESTE and key_orig in (_EIXO_CENTRO | _EIXO_NORTE | _EIXO_LESTE)
    ):
        if "scia/estrutural" not in pares:
            return "SCIA/Estrutural"  # Corredor DF-095 (Estrutural), contornando o Parque Nacional
    if (key_orig in _EIXO_LESTE and key_dest in (_EIXO_CENTRO | _EIXO_OESTE)) or (
        key_dest in _EIXO_LESTE and key_orig in (_EIXO_CENTRO | _EIXO_OESTE)
    ):
        if "lago sul" not in pares:
            return "Lago Sul"  # Contorno do Lago Paranoá / Ponte JK / EPDB

    dist_total = math.hypot(lat2 - lat1, lon2 - lon1)
    if dist_total < 0.045:
        return None

    mid_lat = (lat1 + lat2) / 2.0
    mid_lon = (lon1 + lon2) / 2.0

    melhor_ra: str | None = None
    menor_dist_mid = float("inf")

    for ra_key, (rlat, rlon) in RA_COORDINATES.items():
        if ra_key in (key_orig, key_dest):
            continue
        d_orig = math.hypot(rlat - lat1, rlon - lon1)
        d_dest = math.hypot(rlat - lat2, rlon - lon2)
        if d_orig >= dist_total * 0.85 or d_dest >= dist_total * 0.85:
            continue
        d_mid = math.hypot(rlat - mid_lat, rlon - mid_lon)
        if d_mid < menor_dist_mid:
            menor_dist_mid = d_mid
            melhor_ra = RA_CANONICAL_NAMES[ra_key]

    return melhor_ra


def _safe_series_item(container: dict, key: str, idx: int):
    """Extrai item de uma série sem risco de IndexError se a lista for curta ou inválida."""
    series = container.get(key)
    if not isinstance(series, list) or idx < 0 or idx >= len(series):
        return None
    return series[idx]


def _parse_finite_float(value) -> tuple[float | None, bool]:
    """Valida e converte um valor numérico finito. Retorna (valor, valido)."""
    if value is None:
        return (None, True)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return (None, False)
    fval = float(value)
    if not math.isfinite(fval):
        return (None, False)
    return (fval, True)


def _parse_int_code(value) -> tuple[int | None, bool]:
    """Valida e converte um código inteiro finito."""
    if value is None:
        return (None, True)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return (None, False)
    fval = float(value)
    if not math.isfinite(fval) or not fval.is_integer():
        return (None, False)
    return (int(fval), True)


def _format_fallback_note(ra_name: str | None, is_fallback: bool) -> str | None:
    if not is_fallback:
        return None
    raw = (ra_name or "").strip()
    if not raw or normalize_ra_name(raw) in ("nao informada", "nao informado", "df"):
        return "Região do passeio não informada; previsão consultada para a referência central de Brasília (Plano Piloto)."
    return f"Região '{raw}' não identificada entre as 37 RAs; previsão consultada para a referência central de Brasília (Plano Piloto)."


def _extract_hourly_shifts(data: dict, date_str: str) -> dict[str, dict] | None:
    """Extrai e agrega a previsão por turno (manhã: 06-11h, tarde: 12-17h, noite: 18-23h) se houver bloco hourly."""
    hourly = data.get("hourly")
    if not isinstance(hourly, dict):
        return None
    times = hourly.get("time")
    if not isinstance(times, list) or not times:
        return None

    indices_por_turno: dict[str, list[int]] = {"manha": [], "tarde": [], "noite": []}
    prefix = f"{date_str}T"
    for idx, t_str in enumerate(times):
        if not isinstance(t_str, str) or not t_str.startswith(prefix):
            continue
        try:
            hora = int(t_str[len(prefix):len(prefix) + 2])
        except ValueError:
            continue
        for turno, horas in SHIFT_HOURS.items():
            if hora in horas:
                indices_por_turno[turno].append(idx)

    if not any(indices_por_turno.values()):
        return None

    resultado_turnos: dict[str, dict] = {}
    for turno, idxs in indices_por_turno.items():
        if not idxs:
            continue
        temps: list[float] = []
        probs: list[float] = []
        precips: list[float] = []
        wcodes: list[int] = []
        for i in idxs:
            t_val, ok_t = _parse_finite_float(_safe_series_item(hourly, "temperature_2m", i))
            p_val, ok_p = _parse_finite_float(_safe_series_item(hourly, "precipitation_probability", i))
            pr_val, ok_pr = _parse_finite_float(_safe_series_item(hourly, "precipitation", i))
            wc_val, ok_wc = _parse_int_code(_safe_series_item(hourly, "weather_code", i))
            if ok_t and t_val is not None:
                temps.append(t_val)
            if ok_p and p_val is not None and 0.0 <= p_val <= 100.0:
                probs.append(p_val)
            if ok_pr and pr_val is not None and pr_val >= 0.0:
                precips.append(pr_val)
            if ok_wc and wc_val is not None and wc_val in WMO_WEATHER_CODES:
                wcodes.append(wc_val)

        if not wcodes and not probs and not precips:
            continue

        w_worst = max(wcodes) if wcodes else None
        prob_max = int(round(max(probs))) if probs else None
        precip_sum = round(sum(precips), 2) if precips else None
        t_max = round(max(temps), 1) if temps else None
        t_min = round(min(temps), 1) if temps else None
        desc, is_rain = WMO_WEATHER_CODES.get(w_worst, ("Condição variável", False)) if w_worst is not None else (None, False)
        chove_turno = (
            (prob_max is not None and prob_max >= 50)
            or is_rain
            or (precip_sum is not None and precip_sum >= 1.0)
        )
        resultado_turnos[turno] = {
            "turno": turno,
            "temperatura_maxima": t_max,
            "temperatura_minima": t_min,
            "probabilidade_chuva": prob_max,
            "precipitacao_mm": precip_sum,
            "codigo_clima": w_worst,
            "descricao_clima": desc,
            "chove": chove_turno,
        }

    return resultado_turnos if resultado_turnos else None


async def get_weather_forecast(
    regiao: str | None,
    data_consulta: date,
    client: httpx.AsyncClient | None = None,
    *,
    use_cache: bool = True,
    periodo: Period | None = None,
) -> WeatherForecast:
    """Consulta a previsão meteorológica na Open-Meteo para a RA, data e turno especificados."""
    canonical_key, ra_display, (lat, lon), is_fallback = resolve_ra(regiao)
    fallback_note = _format_fallback_note(regiao, is_fallback)
    date_str = data_consulta.isoformat()
    turno_chave = periodo if periodo in ("manha", "tarde", "noite") else "dia_inteiro"

    # C-05: Distinguir datas passadas e datas além da janela de 16 dias da Open-Meteo
    hoje = today_local()
    delta_dias = (data_consulta - hoje).days
    if delta_dias < 0:
        return WeatherForecast(
            regiao=ra_display,
            regiao_normalizada=canonical_key,
            latitude=lat,
            longitude=lon,
            localizacao_aproximada=is_fallback,
            data=data_consulta,
            status="fora_da_cobertura",
            recomendacao_ambiente="indiferente",
            turno_avaliado=turno_chave,
            aviso=f"A data {data_consulta.strftime('%d/%m/%Y')} está no passado e fora da janela de previsão meteorológica.",
        )
    if delta_dias >= MAX_FORECAST_DAYS:
        nota_sazonal, chove_sazonal, estacao_df = _build_inmet_seasonal_note(
            data_consulta, motivo="planejamento_mensal"
        )
        ref_inmet = get_inmet_monthly_reference(data_consulta)
        return WeatherForecast(
            regiao=ra_display,
            regiao_normalizada=canonical_key,
            latitude=lat,
            longitude=lon,
            localizacao_aproximada=is_fallback,
            data=data_consulta,
            status="fora_da_cobertura",
            temperatura_maxima=float(ref_inmet["temp_max"]),
            temperatura_minima=float(ref_inmet["temp_min"]),
            probabilidade_chuva=int(ref_inmet["prob_diaria_pct"]),
            recomendacao_ambiente="indiferente",
            estimativa_sazonal_inmet=True,
            chove_preventivo=chove_sazonal,
            estacao_sazonal_df=estacao_df,
            turno_avaliado=turno_chave,
            aviso=(
                f"A previsão para {data_consulta.strftime('%d/%m/%Y')} está fora da janela de cobertura "
                f"de {MAX_FORECAST_DAYS} dias da API meteorológica. {nota_sazonal}"
            ),
        )

    cache = None
    if use_cache:
        cache = _WEATHER_CACHE if client is None else _WEATHER_CACHE_BY_CLIENT.setdefault(client, {})
    cache_key = (canonical_key, date_str, turno_chave)
    now_mono = time.monotonic()

    if cache is not None and cache_key in cache:
        cached_at, cached_forecast = cache[cache_key]
        if (now_mono - cached_at) <= WEATHER_CACHE_TTL_SECONDS:
            if cached_forecast.regiao == ra_display and cached_forecast.localizacao_aproximada == is_fallback:
                return cached_forecast.model_copy(deep=True)

    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        f"&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum"
        f"&hourly=weather_code,temperature_2m,precipitation_probability,precipitation"
        f"&forecast_days={MAX_FORECAST_DAYS}"
        f"&timezone=America%2FSao_Paulo"
    )

    async def fetch_with_retry(c: httpx.AsyncClient) -> httpx.Response:
        ultima_exc: Exception | None = None
        for tentativa in range(2):
            try:
                resp = await c.get(url, timeout=4.0)
                if resp.status_code in (502, 503, 504) and tentativa == 0:
                    continue
                return resp
            except (httpx.TimeoutException, httpx.ConnectError) as exc:
                ultima_exc = exc
                if tentativa == 0:
                    continue
                raise
        if ultima_exc is not None:
            raise ultima_exc
        raise RuntimeError("Falha ao consultar Open-Meteo")

    nota_contingencia, chove_contingencia, estacao_contingencia = _build_inmet_seasonal_note(
        data_consulta, motivo="contingencia_api"
    )

    try:
        if client is not None:
            response = await fetch_with_retry(client)
        else:
            async with httpx.AsyncClient(trust_env=False) as temp_client:
                response = await fetch_with_retry(temp_client)

        if response.status_code != 200:
            return WeatherForecast(
                regiao=ra_display,
                regiao_normalizada=canonical_key,
                latitude=lat,
                longitude=lon,
                localizacao_aproximada=is_fallback,
                data=data_consulta,
                status="indisponivel",
                recomendacao_ambiente="indiferente",
                estimativa_sazonal_inmet=True,
                chove_preventivo=chove_contingencia,
                estacao_sazonal_df=estacao_contingencia,
                turno_avaliado=turno_chave,
                aviso=f"Previsão do tempo indisponível no serviço meteorológico (HTTP {response.status_code}). {nota_contingencia}",
            )

        data = response.json()
        if not isinstance(data, dict):
            return WeatherForecast(
                regiao=ra_display,
                regiao_normalizada=canonical_key,
                latitude=lat,
                longitude=lon,
                localizacao_aproximada=is_fallback,
                data=data_consulta,
                status="indisponivel",
                recomendacao_ambiente="indiferente",
                estimativa_sazonal_inmet=True,
                chove_preventivo=chove_contingencia,
                estacao_sazonal_df=estacao_contingencia,
                turno_avaliado=turno_chave,
                aviso=f"Resposta inválida do serviço meteorológico. {nota_contingencia}",
            )

        daily = data.get("daily")
        if not isinstance(daily, dict):
            return WeatherForecast(
                regiao=ra_display,
                regiao_normalizada=canonical_key,
                latitude=lat,
                longitude=lon,
                localizacao_aproximada=is_fallback,
                data=data_consulta,
                status="indisponivel",
                recomendacao_ambiente="indiferente",
                estimativa_sazonal_inmet=True,
                chove_preventivo=chove_contingencia,
                estacao_sazonal_df=estacao_contingencia,
                turno_avaliado=turno_chave,
                aviso=f"Dados diários ausentes na resposta do serviço meteorológico. {nota_contingencia}",
            )

        dates_list = daily.get("time")
        if not isinstance(dates_list, list) or not all(isinstance(d, str) for d in dates_list):
            return WeatherForecast(
                regiao=ra_display,
                regiao_normalizada=canonical_key,
                latitude=lat,
                longitude=lon,
                localizacao_aproximada=is_fallback,
                data=data_consulta,
                status="indisponivel",
                recomendacao_ambiente="indiferente",
                estimativa_sazonal_inmet=True,
                chove_preventivo=chove_contingencia,
                estacao_sazonal_df=estacao_contingencia,
                turno_avaliado=turno_chave,
                aviso=f"Série temporal inválida na resposta do serviço meteorológico. {nota_contingencia}",
            )

        if date_str not in dates_list:
            return WeatherForecast(
                regiao=ra_display,
                regiao_normalizada=canonical_key,
                latitude=lat,
                longitude=lon,
                localizacao_aproximada=is_fallback,
                data=data_consulta,
                status="fora_da_cobertura",
                recomendacao_ambiente="indiferente",
                estimativa_sazonal_inmet=True,
                chove_preventivo=chove_contingencia,
                estacao_sazonal_df=estacao_contingencia,
                turno_avaliado=turno_chave,
                aviso=f"A previsão para {data_consulta.strftime('%d/%m/%Y')} está fora da janela de previsão da API. {nota_contingencia}",
            )

        idx = dates_list.index(date_str)
        t_max, ok_tmax = _parse_finite_float(_safe_series_item(daily, "temperature_2m_max", idx))
        t_min, ok_tmin = _parse_finite_float(_safe_series_item(daily, "temperature_2m_min", idx))
        prob_raw, ok_prob = _parse_finite_float(_safe_series_item(daily, "precipitation_probability_max", idx))
        precip_mm, ok_precip = _parse_finite_float(_safe_series_item(daily, "precipitation_sum", idx))
        w_code, ok_wcode = _parse_int_code(_safe_series_item(daily, "weather_code", idx))

        # C-02: Validação de consistência numérica, limites e finitude
        prob_invalida = prob_raw is not None and not (0.0 <= prob_raw <= 100.0)
        precip_invalida = precip_mm is not None and precip_mm < 0.0
        temp_invalida = (t_max is not None and t_min is not None and t_max < t_min)
        wcode_invalido = w_code is not None and w_code not in WMO_WEATHER_CODES

        if not (ok_tmax and ok_tmin and ok_prob and ok_precip and ok_wcode) or prob_invalida or precip_invalida or temp_invalida or wcode_invalido:
            return WeatherForecast(
                regiao=ra_display,
                regiao_normalizada=canonical_key,
                latitude=lat,
                longitude=lon,
                localizacao_aproximada=is_fallback,
                data=data_consulta,
                status="indisponivel",
                recomendacao_ambiente="indiferente",
                estimativa_sazonal_inmet=True,
                chove_preventivo=chove_contingencia,
                estacao_sazonal_df=estacao_contingencia,
                turno_avaliado=turno_chave,
                aviso=f"Dados meteorológicos inconsistentes ou inválidos para {ra_display} em {data_consulta.strftime('%d/%m/%Y')}. {nota_contingencia}",
            )

        # Evolução 3: Análise por turno (manhã, tarde, noite) quando dados horários estão presentes
        previsao_turnos = _extract_hourly_shifts(data, date_str)
        chove_outro_turno = False
        if turno_chave in ("manha", "tarde", "noite") and previsao_turnos and turno_chave in previsao_turnos:
            dados_turno = previsao_turnos[turno_chave]
            t_max = dados_turno["temperatura_maxima"] if dados_turno["temperatura_maxima"] is not None else t_max
            t_min = dados_turno["temperatura_minima"] if dados_turno["temperatura_minima"] is not None else t_min
            prob_chuva = dados_turno["probabilidade_chuva"]
            precip_mm = dados_turno["precipitacao_mm"]
            w_code = dados_turno["codigo_clima"]
            desc = dados_turno["descricao_clima"]
            chove = bool(dados_turno["chove"])
            chove_outro_turno = any(
                info["chove"] for t_nome, info in previsao_turnos.items() if t_nome != turno_chave
            )
        else:
            prob_chuva = int(round(prob_raw)) if prob_raw is not None else None
            desc, is_rain_code = WMO_WEATHER_CODES.get(w_code, ("Condição não informada", False)) if w_code is not None else (None, False)
            chove = (
                (prob_chuva is not None and prob_chuva >= 50)
                or is_rain_code
                or (precip_mm is not None and precip_mm >= 2.0)
            )

        # C-02: Não recomendar céu aberto quando faltam indicadores para confirmar tempo firme
        if not chove and (w_code is None or prob_chuva is None or precip_mm is None):
            return WeatherForecast(
                regiao=ra_display,
                regiao_normalizada=canonical_key,
                latitude=lat,
                longitude=lon,
                localizacao_aproximada=is_fallback,
                data=data_consulta,
                status="indisponivel",
                temperatura_maxima=t_max,
                temperatura_minima=t_min,
                probabilidade_chuva=prob_chuva,
                precipitacao_mm=precip_mm,
                codigo_clima=w_code,
                descricao_clima=desc,
                chove=False,
                recomendacao_ambiente="indiferente",
                estimativa_sazonal_inmet=True,
                chove_preventivo=chove_contingencia,
                estacao_sazonal_df=estacao_contingencia,
                turno_avaliado=turno_chave,
                previsao_turnos=previsao_turnos,
                aviso=(
                    f"Dados meteorológicos incompletos para {ra_display} em {data_consulta.strftime('%d/%m/%Y')}; "
                    f"não é possível confirmar condições para atividades ao ar livre. {nota_contingencia}"
                ),
            )

        recomendacao = "coberto" if chove else "aberto"
        aviso_partes: list[str] = []

        # C-06: Descrever apenas os indicadores efetivamente disponíveis (nunca inventar 0% quando prob_chuva é None)
        if chove:
            condicao_texto = (desc or "Chuva").lower()
            detalhes_chuva: list[str] = []
            if prob_chuva is not None:
                detalhes_chuva.append(f"com {prob_chuva}% de chance de chuva")
            if precip_mm is not None and precip_mm > 0 and prob_chuva is None:
                detalhes_chuva.append(f"com volume previsto de {precip_mm:.1f} mm")
            if turno_chave in SHIFT_LABELS and previsao_turnos and turno_chave in previsao_turnos:
                detalhes_chuva.append(f"no turno da {SHIFT_LABELS[turno_chave]}")
            sufixo = f" {' '.join(detalhes_chuva)}" if detalhes_chuva else ""
            aviso_partes.append(
                f"Atenção ao clima em {ra_display}: {condicao_texto} prevista para {data_consulta.strftime('%d/%m/%Y')}"
                f"{sufixo}. Opções cobertas (cinemas, teatros e museus) são recomendadas."
            )
        elif chove_outro_turno and turno_chave in SHIFT_LABELS:
            aviso_partes.append(
                f"No turno da {SHIFT_LABELS[turno_chave]} o tempo está firme em {ra_display}, "
                f"mas há previsão de chuva em outro período do dia {data_consulta.strftime('%d/%m/%Y')}; "
                f"programe o deslocamento com antecedência."
            )

        if fallback_note:
            aviso_partes.append(fallback_note)

        aviso = " ".join(aviso_partes) if aviso_partes else None

        resultado = WeatherForecast(
            regiao=ra_display,
            regiao_normalizada=canonical_key,
            latitude=lat,
            longitude=lon,
            localizacao_aproximada=is_fallback,
            data=data_consulta,
            status="disponivel",
            temperatura_maxima=t_max,
            temperatura_minima=t_min,
            probabilidade_chuva=prob_chuva,
            precipitacao_mm=precip_mm,
            codigo_clima=w_code,
            descricao_clima=desc,
            chove=chove,
            chove_preventivo=chove,
            recomendacao_ambiente=recomendacao,
            turno_avaliado=turno_chave,
            previsao_turnos=previsao_turnos,
            aviso=aviso,
        )

        if cache is not None:
            cache[cache_key] = (now_mono, resultado.model_copy(deep=True))

        return resultado

    except Exception as exc:
        logger.warning("Falha ao consultar Open-Meteo para %s (%s): %s", ra_display, date_str, exc)
        return WeatherForecast(
            regiao=ra_display,
            regiao_normalizada=canonical_key,
            latitude=lat,
            longitude=lon,
            localizacao_aproximada=is_fallback,
            data=data_consulta,
            status="indisponivel",
            recomendacao_ambiente="indiferente",
            estimativa_sazonal_inmet=True,
            chove_preventivo=chove_contingencia,
            estacao_sazonal_df=estacao_contingencia,
            turno_avaliado=turno_chave,
            aviso=f"Previsão do tempo temporariamente indisponível. {nota_contingencia}",
        )


def enrich_forecast_with_route(
    clima_destino: WeatherForecast,
    clima_origem: WeatherForecast | None = None,
    clima_rota: WeatherForecast | None = None,
    *,
    meio_transporte: str | None = None,
) -> WeatherForecast:
    """Enriquece a previsão do destino com a análise climática da Origem e do Corredor da Rota."""
    copia = clima_destino.model_copy(deep=True)
    if clima_origem is not None:
        copia.regiao_origem = clima_origem.regiao
    if clima_rota is not None:
        copia.regiao_rota_intermediaria = clima_rota.regiao

    trechos_chuva: list[str] = []
    tempestade_rota = False

    for rotulo, prev in (("saída", clima_origem), ("corredor da rota", clima_rota)):
        if prev is None or prev.regiao_normalizada == copia.regiao_normalizada:
            continue
        if prev.chove:
            trechos_chuva.append(f"{prev.regiao} ({rotulo})")
            if (
                (prev.codigo_clima is not None and prev.codigo_clima >= 80)
                or (prev.probabilidade_chuva is not None and prev.probabilidade_chuva >= 75)
                or (prev.precipitacao_mm is not None and prev.precipitacao_mm >= 10.0)
            ):
                tempestade_rota = True

    if not trechos_chuva:
        return copia

    copia.chove_no_trajeto = True
    lista_trechos = " e ".join(trechos_chuva)
    if not copia.chove:
        alerta = (
            f"Alerta de Chuva no Trajeto: o destino ({copia.regiao}) está sem chuva prevista, "
            f"mas há previsão de chuva no deslocamento passando por {lista_trechos}."
        )
        if meio_transporte == "moto" or tempestade_rota:
            copia.chove_preventivo = True
            copia.recomendacao_ambiente = "coberto"
            alerta += " Por segurança no deslocamento, recomendamos priorizar opções cobertas ou próximas."
    else:
        alerta = f"Também há previsão de chuva no trajeto passando por {lista_trechos}."

    copia.alerta_trajeto = alerta
    copia.aviso = f"{copia.aviso} {alerta}".strip() if copia.aviso else alerta
    return copia


async def get_route_weather_forecast(
    origem: str | None,
    destino: str | None,
    data_consulta: date,
    client: httpx.AsyncClient | None = None,
    *,
    meio_transporte: str | None = None,
    periodo: Period | None = None,
    use_cache: bool = True,
) -> WeatherForecast:
    """Avalia o clima do trajeto completo: Origem -> RA Intermediária na Rota -> Destino."""
    # 1. Consulta o destino primeiro (ponto principal do passeio)
    clima_dest = await get_weather_forecast(
        destino or origem, data_consulta, client, use_cache=use_cache, periodo=periodo
    )
    # Se a API estiver indisponível ou a data estiver fora da cobertura de 16 dias,
    # não repete chamadas extras para a rota/origem (evita latência desnecessária).
    if clima_dest.status != "disponivel" or not origem or not destino:
        return clima_dest

    key_orig, _, _, fb_orig = resolve_ra(origem)
    key_dest, _, _, fb_dest = resolve_ra(destino)
    if fb_orig or fb_dest or key_orig == key_dest:
        return clima_dest

    # 2. Identifica a RA intermediária no corredor viário e consulta origem + rota em paralelo
    ra_intermediaria = find_intermediate_route_ra(origem, destino)
    if ra_intermediaria:
        clima_rota, clima_orig = await asyncio.gather(
            get_weather_forecast(ra_intermediaria, data_consulta, client, use_cache=use_cache, periodo=periodo),
            get_weather_forecast(origem, data_consulta, client, use_cache=use_cache, periodo=periodo),
        )
    else:
        clima_rota = None
        clima_orig = await get_weather_forecast(
            origem, data_consulta, client, use_cache=use_cache, periodo=periodo
        )

    return enrich_forecast_with_route(
        clima_dest, clima_orig, clima_rota, meio_transporte=meio_transporte
    )


async def get_weather_forecasts_for_regions(
    regioes: Iterable[str | None],
    data_consulta: date,
    client: httpx.AsyncClient | None = None,
    *,
    use_cache: bool = True,
    periodo: Period | None = None,
) -> dict[str, WeatherForecast]:
    """Consulta a previsão para múltiplos destinos agrupando RAs equivalentes (sem repetir chamadas)."""
    forecasts: dict[str, WeatherForecast] = {}
    for regiao in regioes:
        canonical_key, _, _, is_fallback = resolve_ra(regiao)
        group_key = canonical_key if not is_fallback else f"fallback:{normalize_ra_name(regiao) or 'df'}"
        if group_key in forecasts:
            continue
        forecast = await get_weather_forecast(
            regiao, data_consulta, client, use_cache=use_cache, periodo=periodo
        )
        forecasts[group_key] = forecast
        if not is_fallback:
            forecasts[canonical_key] = forecast
    return forecasts
