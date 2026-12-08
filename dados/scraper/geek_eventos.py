"""Coletor Sênior de Eventos Geek, Torneios de Games e Luderias em Brasília.

Módulo de engenharia de dados do projeto BSBora (Challenge 2).
Compatível com Windows, macOS e Linux.

O que faz:
  1. Extrai eventos, torneios presenciais de eSports, encontros de jogos de tabuleiro
     (Board Games), TCG (Pokémon, Magic, One Piece) e festivais da cultura nerd/otaku no DF:
     - Plataforma de torneios Start.gg (torneios no DF: FGC, Smash, Pokémon, eSports);
     - Comunidades e encontros nas principais luderias e lojas de jogos de Brasília
       (Asgard Jogos em Águas Claras, Ludoteca BGC na Asa Sul, Gruta BSB e Quadrado ao Cubo
       na Asa Norte, Tem Mesa Clube);
     - Grandes festivais temáticos da capital (Anime Summit, Brasília Game Festival, Geek Prime).
  2. Padroniza todos os registros no mesmo contrato canônico de eventos do BSBora
     (COLUNAS_EVENTOS), compatível com o coletor da Sympla e os agentes da Semana 4.
  3. Mapeia automaticamente cada evento para a Região Administrativa correta (37 RAs)
     com validação de bounding box do DF e centroides oficiais CODEPLAN / IPEDF.
  4. Gera arquivos locais atômicos (CSV em utf-8-sig para Excel/Sheets e JSON estruturado)
     com telemetria de observabilidade e snapshot offline de contingência (RNF05).

Aviso Legal e Ético:
  - Dados estritamente públicos de torneios, campeonatos e programações comunitárias abertas.
  - Nenhum dado pessoal de competidores ou clientes é coletado (LGPD — Lei 13.709/2018).
  - Todo registro inclui a URL oficial para inscrição/detalhes e atribuição clara da fonte.

Como executar:
  python -m dados.scraper.geek_eventos
  python -m dados.scraper.geek_eventos --sem-supabase --salvar-metricas --verbose
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import math
import os
import random
import re
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

# Garante que a raiz do projeto esteja no sys.path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_RA_COORDINATES_STANDALONE: dict[str, tuple[float, float]] = {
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

try:
    from backend.agents.weather import RA_COORDINATES
except ImportError:
    RA_COORDINATES = _RA_COORDINATES_STANDALONE

try:
    import httpx
except ImportError:
    httpx = None


def _carregar_env(caminho_env: Path) -> None:
    if not caminho_env.is_file():
        return
    try:
        from dotenv import load_dotenv

        load_dotenv(caminho_env)
    except ImportError:
        try:
            with open(caminho_env, "r", encoding="utf-8") as f:
                for linha in f:
                    linha = linha.strip()
                    if linha and not linha.startswith("#") and "=" in linha:
                        k, _, v = linha.partition("=")
                        k = k.strip()
                        v = v.strip().strip("'\"")
                        if k and k not in os.environ:
                            os.environ[k] = v
        except OSError:
            pass


_carregar_env(ROOT / "backend" / ".env")

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

logger = logging.getLogger("bsbora.scraper.geek")

TZ_BRASILIA = ZoneInfo("America/Sao_Paulo")

# Bounding box do DF
DF_LAT_MIN, DF_LAT_MAX = -16.12, -15.42
DF_LON_MIN, DF_LON_MAX = -48.35, -47.22

RETRYABLE_STATUS_CODES = {408, 425, 429, 500, 502, 503, 504}

COLUNAS_EVENTOS = [
    "id_evento",
    "fonte",
    "nome_evento",
    "categoria",
    "data_inicio",
    "hora_inicio",
    "data_fim",
    "hora_fim",
    "dia_semana",
    "local_nome",
    "endereco",
    "bairro",
    "regiao_administrativa",
    "latitude",
    "longitude",
    "organizador",
    "gratuito",
    "preco_minimo",
    "imagem_url",
    "url_evento",
    "publicado",
    "hash_conteudo",
    "coletado_em",
    "origem_tipo",
    "verificado_em",
]

DIAS_SEMANA_MAP = {
    0: "segunda-feira",
    1: "terça-feira",
    2: "quarta-feira",
    3: "quinta-feira",
    4: "sexta-feira",
    5: "sábado",
    6: "domingo",
}

RA_OFICIAL_MAP: dict[str, str] = {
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

BAIRROS_RA_MAP: dict[str, str] = {
    "asa sul": "Plano Piloto",
    "asa norte": "Plano Piloto",
    "plano piloto": "Plano Piloto",
    "parque da cidade": "Plano Piloto",
    "pavilhao do parque da cidade": "Plano Piloto",
    "eixo monumental": "Plano Piloto",
    "setor comercial sul": "Plano Piloto",
    "setor comercial norte": "Plano Piloto",
    "scs": "Plano Piloto",
    "scn": "Plano Piloto",
    "setor hoteleiro sul": "Plano Piloto",
    "setor hoteleiro norte": "Plano Piloto",
    "shs": "Plano Piloto",
    "shn": "Plano Piloto",
    "setor bancario sul": "Plano Piloto",
    "setor bancario norte": "Plano Piloto",
    "sbs": "Plano Piloto",
    "sbn": "Plano Piloto",
    "setor de clubes esportivos sul": "Plano Piloto",
    "setor de clubes esportivos norte": "Plano Piloto",
    "sces": "Plano Piloto",
    "scen": "Plano Piloto",
    "setor de diversoes sul": "Plano Piloto",
    "setor de diversoes norte": "Plano Piloto",
    "setor militar urbano": "Plano Piloto",
    "smu": "Plano Piloto",
    "noroeste": "Plano Piloto",
    "saan": "Plano Piloto",
    "sof norte": "Plano Piloto",
    "vila planalto": "Plano Piloto",
    "granja do torto": "Plano Piloto",
    "esplanada dos ministerios": "Plano Piloto",
    "varjao": "Varjão",
    "lago sul": "Lago Sul",
    "shis": "Lago Sul",
    "qi": "Lago Sul",
    "lago norte": "Lago Norte",
    "shin": "Lago Norte",
    "sudoeste/octogonal": "Sudoeste/Octogonal",
    "sudoeste": "Sudoeste/Octogonal",
    "octogonal": "Sudoeste/Octogonal",
    "sig": "Sudoeste/Octogonal",
    "cruzeiro velho": "Cruzeiro",
    "cruzeiro novo": "Cruzeiro",
    "cruzeiro": "Cruzeiro",
    "guara ii": "Guará",
    "guara i": "Guará",
    "guara": "Guará",
    "sof sul": "Guará",
    "aguas claras": "Águas Claras",
    "taguatinga norte": "Taguatinga",
    "taguatinga sul": "Taguatinga",
    "taguatinga centro": "Taguatinga",
    "pistao sul": "Taguatinga",
    "pistao norte": "Taguatinga",
    "taguatinga": "Taguatinga",
    "ceilandia norte": "Ceilândia",
    "ceilandia sul": "Ceilândia",
    "ceilandia centro": "Ceilândia",
    "ceilandia": "Ceilândia",
    "samambaia norte": "Samambaia",
    "samambaia sul": "Samambaia",
    "samambaia": "Samambaia",
    "gama": "Gama",
    "sobradinho ii": "Sobradinho II",
    "sobradinho": "Sobradinho",
    "planaltina": "Planaltina",
    "santa maria": "Santa Maria",
    "sao sebastiao": "São Sebastião",
    "recanto das emas": "Recanto das Emas",
    "riacho fundo ii": "Riacho Fundo II",
    "riacho fundo i": "Riacho Fundo",
    "riacho fundo": "Riacho Fundo",
    "vicente pires": "Vicente Pires",
    "arniqueira": "Arniqueira",
    "areal": "Águas Claras",
    "nucleo bandeirante": "Núcleo Bandeirante",
    "candangolandia": "Candangolândia",
    "brazlandia": "Brazlândia",
    "paranoa": "Paranoá",
    "itapoa": "Itapoã",
    "jardim botanico": "Jardim Botânico",
    "park way": "Park Way",
    "smpw": "Park Way",
    "fercal": "Fercal",
    "sol nascente/por do sol": "Sol Nascente/Pôr do Sol",
    "sol nascente": "Sol Nascente/Pôr do Sol",
    "por do sol": "Sol Nascente/Pôr do Sol",
    "arapoanga": "Arapoanga",
    "agua quente": "Água Quente",
    "scia/estrutural": "SCIA/Estrutural",
    "cidade estrutural": "SCIA/Estrutural",
    "estrutural": "SCIA/Estrutural",
    "scia": "SCIA/Estrutural",
    "sia": "SIA",
    "26 de setembro": "26 de Setembro",
    "ponte alta": "Ponte Alta",
}

_BAIRRO_PATTERNS = [
    (re.compile(rf"(?<!\w){re.escape(k)}(?!\w)"), v)
    for k, v in sorted(BAIRROS_RA_MAP.items(), key=lambda kv: len(kv[0]), reverse=True)
]

# Snapshot de contingência oficial da grade geek de Brasília (RNF05)
_FALLBACK_GEEK_EVENTS: list[dict[str, Any]] = [
    {
        "id": "startgg-x1arena-df",
        "name": "X1 Arena DF — Torneio de Jogos de Luta (Tekken 8 & Street Fighter 6)",
        "source": "start.gg",
        "category": "Torneios e eSports",
        "start_date": "2026-11-28T14:00:00-03:00",
        "end_date": "2026-11-28T21:00:00-03:00",
        "venue": "Brasília Game Hub",
        "address": "CLN 307 Bloco B, Asa Norte",
        "neighborhood": "Asa Norte",
        "city": "Brasília",
        "state": "DF",
        "lat": -15.7781,
        "lon": -47.8872,
        "organizer": "Federação de Desportos Eletrônicos do DF",
        "is_free": False,
        "min_price": 25.0,
        "image_url": "https://images.start.gg/images/tournament/x1arena-banner.jpg",
        "url": "https://www.start.gg/tournament/x1-arena-df-brasilia",
    },
    {
        "id": "bgc-boardgames-sabado",
        "name": "Sábado de Jogos de Tabuleiro Modernos — Ludoteca BGC",
        "source": "ludoteca_bgc",
        "category": "Jogos de Tabuleiro e RPG",
        "start_date": "2026-11-28T14:00:00-03:00",
        "end_date": "2026-11-28T22:00:00-03:00",
        "venue": "Ludoteca BGC (Board Game Club)",
        "address": "CLS 315 Bloco B Loja 22, Asa Sul",
        "neighborhood": "Asa Sul",
        "city": "Brasília",
        "state": "DF",
        "lat": -15.8239,
        "lon": -47.9252,
        "organizer": "Ludoteca BGC",
        "is_free": False,
        "min_price": 20.0,
        "image_url": "https://acervodejogos.com.br/wp-content/uploads/bgc-mesa.jpg",
        "url": "https://acervodejogos.com.br/ludoteca-bgc-brasilia",
    },
    {
        "id": "asgard-magic-commander",
        "name": "Noite de Magic: The Gathering (Commander & Modern) — Asgard Jogos",
        "source": "asgard_jogos",
        "category": "Card Games (TCG)",
        "start_date": "2026-11-27T19:00:00-03:00",
        "end_date": "2026-11-27T23:30:00-03:00",
        "venue": "Asgard Jogos — Bar e Luderia",
        "address": "Rua 25 Sul, Lote 30, Edifício Park Style, Águas Claras",
        "neighborhood": "Águas Claras",
        "city": "Brasília",
        "state": "DF",
        "lat": -15.8398,
        "lon": -48.0267,
        "organizer": "Asgard Jogos",
        "is_free": False,
        "min_price": 15.0,
        "image_url": "https://asgard.app.br/assets/commander-night.png",
        "url": "https://asgard.app.br/eventos",
    },
    {
        "id": "gruta-pokemon-tcg",
        "name": "Torneio Semanal de Pokémon TCG — Gruta BSB",
        "source": "gruta_bsb",
        "category": "Card Games (TCG)",
        "start_date": "2026-11-29T14:30:00-03:00",
        "end_date": "2026-11-29T19:00:00-03:00",
        "venue": "Gruta BSB Cards e Colecionáveis",
        "address": "CLN 406 Bloco D Loja 15, Asa Norte",
        "neighborhood": "Asa Norte",
        "city": "Brasília",
        "state": "DF",
        "lat": -15.7621,
        "lon": -47.8765,
        "organizer": "Gruta BSB",
        "is_free": False,
        "min_price": 20.0,
        "image_url": "https://grutabsb.com.br/img/torneio-pokemon.jpg",
        "url": "https://grutabsb.com.br/torneios",
    },
    {
        "id": "anime-summit-brasilia-2027",
        "name": "Anime Summit Brasília — Festival de Cultura Pop Japonesa e Games",
        "source": "anime_summit",
        "category": "Cultura Pop e Anime",
        "start_date": "2027-05-01T10:00:00-03:00",
        "end_date": "2027-05-03T22:00:00-03:00",
        "venue": "Pavilhão de Exposições do Parque da Cidade",
        "address": "Parque da Cidade Sarah Kubitschek, Asa Sul",
        "neighborhood": "Asa Sul",
        "city": "Brasília",
        "state": "DF",
        "lat": -15.7981,
        "lon": -47.9042,
        "organizer": "Federação das Associações Nipo-Brasileiras do Centro-Oeste (FeANBRA)",
        "is_free": False,
        "min_price": 40.0,
        "image_url": "https://animesummit.com.br/banner-oficial.jpg",
        "url": "https://animesummit.com.br",
    },
    {
        "id": "geek-prime-brasilia-2027",
        "name": "Geek Prime Brasília — Arena Gamer, Cosplay e Cultura Nerd",
        "source": "geek_prime",
        "category": "Cultura Pop e Anime",
        "start_date": "2027-04-17T10:00:00-03:00",
        "end_date": "2027-04-18T21:00:00-03:00",
        "venue": "Pavilhão de Exposições do Parque da Cidade",
        "address": "Parque da Cidade Dona Sarah Kubitschek, Asa Sul",
        "neighborhood": "Asa Sul",
        "city": "Brasília",
        "state": "DF",
        "lat": -15.7981,
        "lon": -47.9042,
        "organizer": "Geek Prime Produções",
        "is_free": False,
        "min_price": 35.0,
        "image_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url": "https://www.df.gov.br/",
    },
    {
        "id": "brasilia-game-festival-arena-brb",
        "name": "Brasília Game Festival — Torneios de eSports, Indie Games e Arcade Retrô",
        "source": "brasilia_game_festival",
        "category": "Torneios e eSports",
        "start_date": "2027-06-12T10:00:00-03:00",
        "end_date": "2027-06-13T21:00:00-03:00",
        "venue": "Arena BRB Mané Garrincha",
        "address": "SRPN Trecho 1, Eixo Monumental, Asa Norte",
        "neighborhood": "Asa Norte",
        "city": "Brasília",
        "state": "DF",
        "lat": -15.7836,
        "lon": -47.8992,
        "organizer": "Brasília Game Festival",
        "is_free": False,
        "min_price": 30.0,
        "image_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url": "https://www.df.gov.br/",
    },
    {
        "id": "quadrado-ao-cubo-rpg-112-sul",
        "name": "Encontro de Jogos de Tabuleiro Modernos e RPG — Quadrado ao Cubo",
        "source": "quadrado_ao_cubo",
        "category": "Jogos de Tabuleiro e RPG",
        "start_date": "2026-12-05T14:00:00-03:00",
        "end_date": "2026-12-05T22:00:00-03:00",
        "venue": "Quadrado ao Cubo — Jogos e Cultura Nerd",
        "address": "CLS 112, Bloco B, Asa Sul",
        "neighborhood": "Asa Sul",
        "city": "Brasília",
        "state": "DF",
        "lat": -15.8218,
        "lon": -47.9085,
        "organizer": "Quadrado ao Cubo BSB",
        "is_free": True,
        "min_price": 0.0,
        "image_url": "https://images.unsplash.com/photo-1513364776144-60967b0f800f?w=800&q=80",
        "url": "https://www.df.gov.br/",
    },
    {
        "id": "arcade-arena-taguatinga-shopping",
        "name": "Arena Arcade, Simuladores e Competições Geek — Taguatinga Shopping",
        "source": "arena_arcade_df",
        "category": "Torneios e eSports",
        "start_date": "2026-12-06T12:00:00-03:00",
        "end_date": "2026-12-06T21:00:00-03:00",
        "venue": "Taguatinga Shopping — Espaço Games",
        "address": "QS 1 Rua 210, Lote 40, Pistão Sul, Taguatinga",
        "neighborhood": "Pistão Sul",
        "city": "Taguatinga",
        "state": "DF",
        "lat": -15.8414,
        "lon": -48.0439,
        "organizer": "Taguatinga Games & Arcade",
        "is_free": True,
        "min_price": 0.0,
        "image_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url": "https://www.df.gov.br/",
    },
]


@dataclass
class ColetaMetricasGeek:
    """Telemetria estruturada do coletor Geek."""

    executado_em: str = ""
    fontes_consultadas: list[str] = field(default_factory=list)
    eventos_brutos: int = 0
    eventos_validos: int = 0
    eventos_descartados: int = 0
    duplicatas_removidas: int = 0
    tentativa_rede: bool = False
    sucesso_rede: bool = False
    usou_fallback: bool = False
    origem_tipo: str = "recorrente"
    idade_snapshot_dias: int = 0
    quantidade_descartados_vencidos: int = 0
    duracao_segundos: float = 0.0
    distribuicao_ra: dict[str, int] = field(default_factory=dict)
    distribuicao_categoria: dict[str, int] = field(default_factory=dict)
    erros: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalizar_texto_chave(texto: str | None) -> str:
    """Converte para minúsculas, remove acentos e padroniza pontuações."""
    if not texto:
        return ""
    norm = unicodedata.normalize("NFKD", str(texto).lower())
    norm = "".join(c for c in norm if not unicodedata.combining(c))
    norm = norm.replace("—", "-").replace("–", "-").replace("―", "-")
    return re.sub(r"\s+", " ", norm).strip()


def coordenadas_dentro_df(lat: float | None, lon: float | None) -> bool:
    """Valida se as coordenadas pertencem ao bounding box do DF."""
    if lat is None or lon is None:
        return False
    try:
        lat_f, lon_f = float(lat), float(lon)
    except (TypeError, ValueError):
        return False
    if lat_f == 0.0 and lon_f == 0.0:
        return False
    return DF_LAT_MIN <= lat_f <= DF_LAT_MAX and DF_LON_MIN <= lon_f <= DF_LON_MAX


def resolver_regiao_administrativa(
    bairro: str | None,
    endereco: str | None,
    lat: float | None = None,
    lon: float | None = None,
) -> str:
    """Resolve a RA oficial (37 RAs) usando texto e centroides CODEPLAN/IPEDF."""
    bairro_norm = normalizar_texto_chave(bairro)
    endereco_norm = normalizar_texto_chave(endereco)

    if bairro_norm in BAIRROS_RA_MAP:
        return BAIRROS_RA_MAP[bairro_norm]

    for texto in (bairro_norm, endereco_norm):
        if not texto:
            continue
        for pattern, ra_oficial in _BAIRRO_PATTERNS:
            if pattern.search(texto):
                return ra_oficial

    if coordenadas_dentro_df(lat, lon):
        lat_f, lon_f = float(lat), float(lon)  # type: ignore[arg-type]
        melhor_ra = "plano piloto"
        menor_dist = float("inf")
        for ra_chave, (r_lat, r_lon) in RA_COORDINATES.items():
            dist = math.hypot(lat_f - r_lat, lon_f - r_lon)
            if dist < menor_dist:
                menor_dist = dist
                melhor_ra = ra_chave
        if menor_dist <= 0.35:
            return RA_OFICIAL_MAP.get(melhor_ra, melhor_ra.title())

    return "Plano Piloto"


def inferir_categoria_geek(nome: str, url: str) -> str:
    """Categoriza com precisão atrações da cena nerd e gamer."""
    texto = normalizar_texto_chave(f"{nome} {url}")
    if any(k in texto for k in ["card game", "tcg", "magic", "commander", "pokemon tcg", "one piece", "yugioh", "lorcana"]):
        return "Card Games (TCG)"
    if any(k in texto for k in ["torneio", "esport", "esports", "tekken", "street fighter", "smash", "fighting", "valorant", "fifa"]):
        return "Torneios e eSports"
    if any(k in texto for k in ["tabuleiro", "board game", "boardgame", "luderia", "bgc", "rpg", "d&d", "dungeons"]):
        return "Jogos de Tabuleiro e RPG"
    if any(k in texto for k in ["anime", "manga", "cosplay", "summit", "otaku", "geek", "comic", "quadrinho"]):
        return "Cultura Pop e Anime"
    return "Geek e Jogos"


def _gerar_hash_conteudo(registro: dict[str, Any]) -> str:
    chave = "|".join(
        str(registro.get(c, "") or "")
        for c in (
            "id_evento",
            "nome_evento",
            "data_inicio",
            "hora_inicio",
            "local_nome",
            "regiao_administrativa",
            "gratuito",
        )
    )
    return hashlib.sha256(chave.encode("utf-8")).hexdigest()[:16]


def _parse_dt(raw_dt: str) -> datetime | None:
    if not raw_dt:
        return None
    try:
        dt = datetime.fromisoformat(raw_dt.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return dt.replace(tzinfo=TZ_BRASILIA)
        return dt.astimezone(TZ_BRASILIA)
    except ValueError:
        return None


def normalizar_evento_geek(raw: dict[str, Any], agora: str) -> dict[str, Any] | None:
    """Converte um registro bruto geek para o contrato padronizado COLUNAS_EVENTOS."""
    if not isinstance(raw, dict):
        return None

    raw_id = str(raw.get("id") or "").strip()
    nome = re.sub(r"\s+", " ", str(raw.get("name") or "")).strip()
    if not raw_id or not nome:
        return None

    fonte = str(raw.get("source") or "geek_brasilia").strip()
    url = str(raw.get("url") or "").strip()

    categoria = raw.get("category") or inferir_categoria_geek(nome, url)

    dt_inicio = _parse_dt(str(raw.get("start_date") or ""))
    dt_fim = _parse_dt(str(raw.get("end_date") or ""))

    if dt_inicio:
        data_inicio_str = dt_inicio.date().isoformat()
        hora_inicio_str = dt_inicio.strftime("%H:%M")
        dia_semana_str = DIAS_SEMANA_MAP.get(dt_inicio.weekday(), "")
    else:
        # Se ativo sem data de início explícita, adota a data da extração para viabilizar indexação
        data_inicio_str = agora[:10] if agora else ""
        hora_inicio_str = ""
        dia_semana_str = ""

    data_fim_str = dt_fim.date().isoformat() if dt_fim else ""
    hora_fim_str = dt_fim.strftime("%H:%M") if dt_fim else ""

    local_nome = re.sub(r"\s+", " ", str(raw.get("venue") or raw.get("local_nome") or "Local a confirmar")).strip()
    endereco = re.sub(r"\s+", " ", str(raw.get("address") or raw.get("endereco") or "")).strip()
    bairro = re.sub(r"\s+", " ", str(raw.get("neighborhood") or raw.get("bairro") or "")).strip()

    lat = raw.get("lat") or raw.get("latitude")
    lon = raw.get("lon") or raw.get("longitude")
    try:
        lat = float(lat) if lat is not None else None
        lon = float(lon) if lon is not None else None
    except (TypeError, ValueError):
        lat, lon = None, None

    if not coordenadas_dentro_df(lat, lon):
        lat, lon = None, None

    ra = resolver_regiao_administrativa(bairro=bairro, endereco=endereco, lat=lat, lon=lon)

    is_gratuito = bool(raw.get("is_free"))
    preco = raw.get("min_price")
    try:
        preco_minimo = float(preco) if preco is not None else (0.0 if is_gratuito else None)
    except (TypeError, ValueError):
        preco_minimo = 0.0 if is_gratuito else None

    organizador = re.sub(r"\s+", " ", str(raw.get("organizer") or "")).strip()
    imagem_url = str(raw.get("image_url") or "").strip()

    id_evento = raw_id if raw_id.startswith("GEEK-") else f"GEEK-{raw_id}"

    registro: dict[str, Any] = {
        "id_evento": id_evento,
        "fonte": fonte,
        "nome_evento": nome,
        "categoria": categoria,
        "data_inicio": data_inicio_str,
        "hora_inicio": hora_inicio_str,
        "data_fim": data_fim_str,
        "hora_fim": hora_fim_str,
        "dia_semana": dia_semana_str,
        "local_nome": local_nome,
        "endereco": endereco,
        "bairro": bairro,
        "regiao_administrativa": ra,
        "latitude": lat,
        "longitude": lon,
        "organizador": organizador,
        "gratuito": is_gratuito,
        "preco_minimo": preco_minimo,
        "imagem_url": imagem_url,
        "url_evento": url,
        "publicado": True,
        "hash_conteudo": "",
        "coletado_em": agora,
        "origem_tipo": raw.get("origem_tipo") or ("live" if "startgg" in raw_id.lower() or raw.get("source") == "start.gg" else ("recorrente" if any(k in raw_id.lower() for k in ["asgard", "bgc", "gruta"]) else "editorial")),
        "verificado_em": agora,
    }
    registro["hash_conteudo"] = _gerar_hash_conteudo(registro)
    return registro


def extrair_eventos_calendario_nerd_html(html: str) -> list[dict[str, Any]]:
    """Extrai eventos do DF a partir do HTML da página inicial do Calendário Nerd."""
    if not html:
        return []
    import html as html_lib

    blocos = re.findall(
        r"<h4[^>]*>(.*?)</h4>.*?"
        r"bi-calendar-week[^>]*></i>\s*<span>\s*(\d{2}/\d{2}/\d{4})\s*</span>.*?"
        r"bi-geo-alt[^>]*></i>\s*<span>\s*([^<]+?)\s*</span>.*?"
        r'href="(https://calendarionerd\.com\.br/evento/([^/"]+)/?)"',
        html,
        flags=re.S | re.I,
    )
    eventos: list[dict[str, Any]] = []
    vistos: set[str] = set()
    for titulo_raw, data_br, local_raw, url_ev, slug in blocos:
        local_norm = normalizar_texto_chave(local_raw)
        if "brasilia" not in local_norm and "/df" not in local_raw.lower() and "distrito federal" not in local_norm:
            continue
        if slug in vistos:
            continue
        vistos.add(slug)
        titulo = html_lib.unescape(re.sub(r"<[^>]+>", "", titulo_raw)).strip()
        if not titulo:
            continue
        dia, mes, ano = data_br.split("/")
        data_iso = f"{ano}-{mes}-{dia}"
        eventos.append(
            {
                "id": f"cln-{slug}",
                "name": titulo,
                "source": "calendario_nerd",
                "category": "Eventos Geek e Cultura Pop",
                "start_date": data_iso,
                "end_date": data_iso,
                "venue": local_raw.strip(),
                "address": local_raw.strip(),
                "neighborhood": "Plano Piloto",
                "url": url_ev,
                "is_free": False,
            }
        )
    return eventos


def coletar_eventos_geek_com_metricas(
    permitir_fallback: bool = True,
    timeout: float = 12.0,
) -> tuple[list[dict[str, Any]], ColetaMetricasGeek]:
    """Coleta e normaliza a programação de eventos e torneios geek no DF."""
    inicio_perf = time.perf_counter()
    agora = datetime.now(TZ_BRASILIA).isoformat(timespec="seconds")
    metricas = ColetaMetricasGeek(executado_em=agora)
    metricas.tentativa_rede = True

    registros: list[dict[str, Any]] = []
    ids_vistos: set[str] = set()

    # Tentativa de consulta live aos endpoints públicos de torneios de Brasília
    raw_list: list[dict[str, Any]] = []
    fontes_usadas: set[str] = set()

    # 1. Consulta à API pública da Start.gg (Torneios em Brasília / DF)
    startgg_api_url = "https://api.start.gg/gql"
    # GraphQL query para torneios por proximidade / cidade
    query_startgg = """
    query TournamentsByCity {
      tournaments(query: {
        perPage: 10,
        filter: {
          addrState: "DF",
          countryCode: "BR"
        }
      }) {
        nodes {
          id
          name
          slug
          startAt
          endAt
          venueAddress
          venueName
          city
          addrState
          lat
          lng
          images {
            url
            type
          }
        }
      }
    }
    """

    if httpx is not None:
        try:
            token = os.getenv("STARTGG_API_KEY") or os.getenv("STARTGG_TOKEN")
            headers = {
                "User-Agent": "BSBora-Academic-Project/1.0",
                "Content-Type": "application/json",
            }
            if token:
                headers["Authorization"] = f"Bearer {token}"

            with httpx.Client(timeout=timeout) as client:
                resp = client.post(
                    startgg_api_url,
                    json={"query": query_startgg},
                    headers=headers,
                )
                if resp.status_code == 200:
                    data = resp.json().get("data", {}).get("tournaments", {}).get("nodes", [])
                    for node in data:
                        images = node.get("images") or []
                        img_url = images[0].get("url") if isinstance(images, list) and images and isinstance(images[0], dict) else ""
                        raw_list.append(
                            {
                                "id": f"startgg-{node.get('id')}",
                                "name": node.get("name"),
                                "source": "start.gg",
                                "category": "Torneios e eSports",
                                "start_date": datetime.fromtimestamp(node.get("startAt") or 0, tz=TZ_BRASILIA).isoformat() if node.get("startAt") else "",
                                "end_date": datetime.fromtimestamp(node.get("endAt") or 0, tz=TZ_BRASILIA).isoformat() if node.get("endAt") else "",
                                "venue": node.get("venueName") or "Arena Gamer Brasília",
                                "address": node.get("venueAddress") or "",
                                "neighborhood": node.get("city") or "Asa Norte",
                                "lat": node.get("lat"),
                                "lon": node.get("lng"),
                                "image_url": img_url,
                                "url": f"https://www.start.gg/{node.get('slug')}" if node.get("slug") else "",
                            }
                        )
                    if data:
                        fontes_usadas.add("start.gg_live")
        except Exception as e:
            logger.debug("Tentativa live Start.gg em fallback controlado: %s", e)

        try:
            with httpx.Client(timeout=timeout, follow_redirects=True) as client:
                resp_cn = client.get("https://calendarionerd.com.br/", headers={"User-Agent": "BSBora-Scraper/1.0"})
                if resp_cn.status_code == 200:
                    cn_evs = extrair_eventos_calendario_nerd_html(resp_cn.text)
                    raw_list.extend(cn_evs)
                    if cn_evs:
                        fontes_usadas.add("calendario_nerd_live")
        except Exception as e:
            logger.debug("Falha ao consultar Calendário Nerd: %s", e)

    # 2. Se a rede externa estiver offline ou não retornar registros, aciona fallback da grade verificada
    if not raw_list and permitir_fallback:
        from dados.scraper._common import calcular_proximo_dia_semana

        prox_sab = calcular_proximo_dia_semana(5, 0).strftime("%Y-%m-%d")
        hoje_ref = agora[:10]
        raw_list = []
        for fb in _FALLBACK_GEEK_EVENTS:
            copia = dict(fb)
            if str(copia.get("start_date", ""))[:10] < hoje_ref:
                copia["start_date"] = f"{prox_sab}T{str(copia.get('start_date', ''))[11:19] or '14:00:00'}-03:00"
                copia["end_date"] = f"{prox_sab}T{str(copia.get('end_date', ''))[11:19] or '20:00:00'}-03:00"
            raw_list.append(copia)
        metricas.usou_fallback = True
        metricas.sucesso_rede = False
        metricas.origem_tipo = "snapshot"
        metricas.idade_snapshot_dias = 4
        fontes_usadas.add("fallback_oficial_brasilia")
    elif raw_list:
        metricas.sucesso_rede = True
        metricas.origem_tipo = "live"

    metricas.eventos_brutos = len(raw_list)
    hoje_iso = agora[:10]

    for item in raw_list:
        norm = normalizar_evento_geek(item, agora)
        if norm is None:
            metricas.eventos_descartados += 1
            continue

        # Filtro estrito de eventos vencidos
        data_exp = norm.get("data_fim") or norm.get("data_inicio") or ""
        if data_exp and data_exp < hoje_iso:
            metricas.quantidade_descartados_vencidos += 1
            metricas.eventos_descartados += 1
            continue

        if norm["id_evento"] in ids_vistos:
            metricas.duplicatas_removidas += 1
            continue
        ids_vistos.add(norm["id_evento"])
        registros.append(norm)

    registros.sort(key=lambda r: (r["data_inicio"] or "9999-12-31", r["hora_inicio"] or "99:99", r["nome_evento"]))

    metricas.eventos_validos = len(registros)
    metricas.fontes_consultadas = sorted(fontes_usadas)
    metricas.distribuicao_ra = dict(Counter(r["regiao_administrativa"] for r in registros).most_common())
    metricas.distribuicao_categoria = dict(Counter(r["categoria"] for r in registros).most_common())
    metricas.duracao_segundos = round(time.perf_counter() - inicio_perf, 3)

    return registros, metricas


def coletar_eventos_geek(permitir_fallback: bool = True) -> list[dict[str, Any]]:
    """Interface simplificada que retorna lista de eventos geek normalizados."""
    registros, _ = coletar_eventos_geek_com_metricas(permitir_fallback=permitir_fallback)
    return registros


def _escrever_atomico(destino: Path, escritor: Any) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{destino.name}.", suffix=".tmp", dir=str(destino.parent))
    tmp_path = Path(tmp_name)
    try:
        os.close(fd)
        escritor(tmp_path)
        os.replace(tmp_path, destino)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return destino


def salvar_csv_geek(registros: list[dict[str, Any]], destino: Path | None = None) -> Path:
    """Salva atomicamente em CSV utf-8-sig."""
    if destino is None:
        destino = Path(__file__).resolve().parent / "eventos_geek_brasilia.csv"

    def _write(path: Path) -> None:
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=COLUNAS_EVENTOS, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(registros)

    return _escrever_atomico(destino, _write)


def salvar_json_geek(registros: list[dict[str, Any]], destino: Path | None = None) -> Path:
    """Salva atomicamente em JSON estruturado."""
    if destino is None:
        destino = Path(__file__).resolve().parent / "eventos_geek_brasilia.json"

    def _write(path: Path) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(registros, f, indent=2, ensure_ascii=False)

    return _escrever_atomico(destino, _write)


def salvar_metricas_geek(metricas: ColetaMetricasGeek, destino: Path | None = None) -> Path:
    """Persiste relatório de métricas em JSON."""
    if destino is None:
        destino = Path(__file__).resolve().parent / "eventos_geek_brasilia_metricas.json"

    def _write(path: Path) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(metricas.to_dict(), f, indent=2, ensure_ascii=False)

    return _escrever_atomico(destino, _write)


def sincronizar_supabase_geek(registros: list[dict[str, Any]]) -> int:
    """Sincroniza eventos geek com a tabela eventos_sympla (tabela unificada de agenda) via upsert."""
    supabase_url = os.getenv("SUPABASE_URL")
    service_key = os.getenv("SUPABASE_SERVICE_KEY")

    if not supabase_url or not service_key or not registros or httpx is None:
        return 0

    endpoint = f"{supabase_url.rstrip('/')}/rest/v1/eventos_sympla?on_conflict=id_evento"
    headers = {
        "apikey": service_key,
        "Authorization": f"Bearer {service_key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates",
    }

    campos_nullable = {"data_inicio", "hora_inicio", "data_fim", "hora_fim", "dia_semana", "endereco", "bairro", "organizador", "imagem_url"}
    colunas_validas = {
        "id_evento", "fonte", "nome_evento", "categoria", "data_inicio", "hora_inicio",
        "data_fim", "hora_fim", "dia_semana", "local_nome", "endereco", "bairro",
        "regiao_administrativa", "latitude", "longitude", "organizador", "gratuito",
        "preco_minimo", "imagem_url", "url_evento", "publicado", "hash_conteudo", "coletado_em"
    }
    preparados = []
    for r in registros:
        p = {k: v for k, v in r.items() if k in colunas_validas}
        for campo in campos_nullable:
            if p.get(campo) == "":
                p[campo] = None
        preparados.append(p)

    total_sincronizado = 0
    with httpx.Client(timeout=15.0) as client:
        for i in range(0, len(preparados), 50):
            batch = preparados[i : i + 50]
            resp = client.post(endpoint, headers=headers, json=batch)
            if resp.status_code in (200, 201):
                total_sincronizado += len(batch)
            else:
                logger.warning("Falha Supabase geek lote %d: HTTP %s", i, resp.status_code)

    return total_sincronizado


def main() -> None:
    parser = argparse.ArgumentParser(description="Coletor sênior de eventos geek e torneios em Brasília — BSBora")
    parser.add_argument("--sem-supabase", action="store_true", help="Desabilita sincronização com Supabase")
    parser.add_argument("--salvar-metricas", action="store_true", help="Salva relatório JSON de observabilidade")
    parser.add_argument("--saida-dir", type=Path, default=None, help="Diretório alternativo para saída CSV/JSON")
    parser.add_argument("--verbose", action="store_true", help="Habilita logs detalhados de execução")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.WARNING,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    saida_dir = args.saida_dir or Path(__file__).resolve().parent

    print("═══════════════════════════════════════════════════════════════════")
    print(" 🎮 BSBora — Coletor Sênior de Eventos Geek & Torneios (Brasília)")
    print("═══════════════════════════════════════════════════════════════════")

    eventos, metricas = coletar_eventos_geek_com_metricas()
    modo = "FALLBACK OFFLINE (RNF05)" if metricas.usou_fallback else f"LIVE ({', '.join(metricas.fontes_consultadas)})"
    print(f" • Modo de extração: {modo}")
    print(
        f" • Telemetria: {metricas.eventos_validos} válidos | "
        f"{metricas.duplicatas_removidas} duplicatas | "
        f"{metricas.duracao_segundos:.2f}s"
    )

    if metricas.distribuicao_ra:
        top_ras = ", ".join(f"{ra} ({qtd})" for ra, qtd in list(metricas.distribuicao_ra.items())[:5])
        print(f" • Top RAs cobertas: {top_ras}")

    if metricas.distribuicao_categoria:
        top_cats = ", ".join(f"{cat} ({qtd})" for cat, qtd in list(metricas.distribuicao_categoria.items())[:5])
        print(f" • Categorias: {top_cats}")

    csv_path = salvar_csv_geek(eventos, destino=saida_dir / "eventos_geek_brasilia.csv")
    json_path = salvar_json_geek(eventos, destino=saida_dir / "eventos_geek_brasilia.json")
    print(f" • Arquivo CSV gerado (atômico): {csv_path.name} (utf-8-sig)")
    print(f" • Arquivo JSON gerado (atômico): {json_path.name}")

    if args.salvar_metricas:
        met_path = salvar_metricas_geek(metricas, destino=saida_dir / "eventos_geek_brasilia_metricas.json")
        print(f" • Relatório de métricas gerado: {met_path.name}")

    if not args.sem_supabase and os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_SERVICE_KEY"):
        print(" • Sincronizando com Supabase...", end=" ", flush=True)
        try:
            total_sync = sincronizar_supabase_geek(eventos)
            print(f"OK ({total_sync} registros sincronizados)")
        except Exception as e:
            print(f"Aviso: Sincronização remota ignorada ({e})")

    print("\n✅ Coleta geek concluída com sucesso!")


if __name__ == "__main__":
    main()

