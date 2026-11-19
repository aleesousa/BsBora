"""Ferramenta de Clima para o Agente de Eventos (BSBora — Semana 4).

Consome a API Open-Meteo para obter previsões meteorológicas no Distrito Federal,
com resolução geográfica por Região Administrativa (RA) e tratamento de resiliência (RNF05).
"""

from datetime import date
import logging
from typing import Literal
import unicodedata

import httpx

from .contracts import WeatherForecast

logger = logging.getLogger(__name__)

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

# Coordenada padrão de Brasília (Plano Piloto / Centro)
DEFAULT_DF_COORDINATES = (-15.7975, -47.8919)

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


def normalize_ra_name(name: str | None) -> str:
    """Normaliza nome da Região Administrativa para casamento confiável de chaves."""
    if not name:
        return ""
    normalized = unicodedata.normalize("NFKD", name.casefold().strip())
    cleaned = "".join(c for c in normalized if not unicodedata.combining(c))
    return cleaned.replace("-", " ")


def get_ra_coordinates(ra_name: str | None) -> tuple[float, float]:
    """Retorna latitude e longitude de uma RA do DF com fallback para Brasília Centro."""
    norm = normalize_ra_name(ra_name)
    if not norm:
        return DEFAULT_DF_COORDINATES
    if norm in RA_COORDINATES:
        return RA_COORDINATES[norm]
    for key, coords in RA_COORDINATES.items():
        if key in norm or norm in key:
            return coords
    # Suporte a identificadores oficiais por código ou numeração romana
    if "36" in norm or "xxxvi" in norm:
        return RA_COORDINATES["26 de setembro"]
    if "37" in norm or "xxxvii" in norm:
        return RA_COORDINATES["ponte alta"]
    return DEFAULT_DF_COORDINATES





async def get_weather_forecast(
    regiao: str | None,
    data_consulta: date,
    client: httpx.AsyncClient | None = None,
) -> WeatherForecast:
    """Consulta a previsão meteorológica na Open-Meteo para a RA e data especificadas."""
    ra_display = regiao if regiao and regiao != "Não informada" else "Brasília (DF)"
    lat, lon = get_ra_coordinates(regiao)
    date_str = data_consulta.isoformat()

    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        f"&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum"
        f"&timezone=America%2FSao_Paulo"
    )

    async def fetch(c: httpx.AsyncClient) -> httpx.Response:
        return await c.get(url, timeout=4.0)

    try:
        if client is not None:
            response = await fetch(client)
        else:
            async with httpx.AsyncClient(trust_env=False) as temp_client:
                response = await fetch(temp_client)

        if response.status_code != 200:
            return WeatherForecast(
                regiao=ra_display,
                data=data_consulta,
                status="indisponivel",
                aviso="Previsão do tempo indisponível no serviço meteorológico.",
            )

        data = response.json()
        if not isinstance(data, dict):
            return WeatherForecast(
                regiao=ra_display,
                data=data_consulta,
                status="indisponivel",
                aviso="Resposta inválida do serviço meteorológico.",
            )
        daily = data.get("daily", {}) if isinstance(data.get("daily"), dict) else {}
        dates_list = daily.get("time", [])

        if date_str not in dates_list:
            return WeatherForecast(
                regiao=ra_display,
                data=data_consulta,
                status="fora_da_cobertura",
                aviso=f"A previsão para {data_consulta.strftime('%d/%m/%Y')} está fora da janela de previsão da API.",
            )

        idx = dates_list.index(date_str)
        t_max = daily.get("temperature_2m_max", [None])[idx]
        t_min = daily.get("temperature_2m_min", [None])[idx]
        prob_chuva = daily.get("precipitation_probability_max", [None])[idx]
        precip_mm = daily.get("precipitation_sum", [None])[idx]
        w_code = daily.get("weather_code", [None])[idx]

        desc, is_rain_code = WMO_WEATHER_CODES.get(w_code, ("Condição variável", False))
        chove = (prob_chuva is not None and prob_chuva >= 50) or is_rain_code or (precip_mm is not None and precip_mm >= 2.0)

        recomendacao = "coberto" if chove else "aberto"
        aviso = None
        if chove:
            aviso = (
                f"Atenção ao clima em {ra_display}: {desc.lower()} prevista para {data_consulta.strftime('%d/%m/%Y')} "
                f"com {prob_chuva or 0}% de chance de chuva. Opções cobertas (cinemas, teatros e museus) são recomendadas."
            )

        return WeatherForecast(
            regiao=ra_display,
            data=data_consulta,
            status="disponivel",
            temperatura_maxima=float(t_max) if t_max is not None else None,
            temperatura_minima=float(t_min) if t_min is not None else None,
            probabilidade_chuva=int(prob_chuva) if prob_chuva is not None else None,
            precipitacao_mm=float(precip_mm) if precip_mm is not None else None,
            codigo_clima=int(w_code) if w_code is not None else None,
            descricao_clima=desc,
            chove=chove,
            recomendacao_ambiente=recomendacao,
            aviso=aviso,
        )

    except Exception as exc:
        logger.warning(f"Falha ao consultar Open-Meteo: {exc}")
        return WeatherForecast(
            regiao=ra_display,
            data=data_consulta,
            status="indisponivel",
            aviso="Previsão do tempo temporariamente indisponível.",
        )
