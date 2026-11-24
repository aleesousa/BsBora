"""Coletor de eventos e shows da Bilheteria Digital para Brasília / DF.

Este módulo realiza a raspagem e normalização de shows musicais, espetáculos
teatrais, comédias stand-up e festivais promovidos na Bilheteria Digital (DF).

Compatível com o contrato unificado de 23 colunas (COLUNAS_EVENTOS) e RNF05.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

URL_BILHETERIA_DIGITAL_DF = "https://www.bilheteriadigital.com/DF/as/1"
BASE_URL = "https://www.bilheteriadigital.com"

COLUNAS_EVENTOS: list[str] = [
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
]

DIAS_SEMANA_PT: list[str] = [
    "segunda-feira",
    "terça-feira",
    "quarta-feira",
    "quinta-feira",
    "sexta-feira",
    "sábado",
    "domingo",
]

MESES_PT: dict[str, int] = {
    "janeiro": 1,
    "fevereiro": 2,
    "março": 3,
    "marco": 3,
    "abril": 4,
    "maio": 5,
    "junho": 6,
    "julho": 7,
    "agosto": 8,
    "setembro": 9,
    "outubro": 10,
    "novembro": 11,
    "dezembro": 12,
}

LOCAIS_MAPEADOS: dict[str, dict[str, Any]] = {
    "arena - mané garrincha": {
        "local_nome": "Arena BRB Mané Garrincha",
        "endereco": "SRPN Portão 1, Asa Norte, Eixo Monumental",
        "bairro": "Eixo Monumental",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7836,
        "longitude": -47.8992,
    },
    "centro de convenções ulysses": {
        "local_nome": "Centro de Convenções Ulysses Guimarães",
        "endereco": "SDC Eixo Monumental, Lote 05",
        "bairro": "Eixo Monumental",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7909,
        "longitude": -47.8995,
    },
    "auditório planalto": {
        "local_nome": "Centro de Convenções Ulysses - Auditório Planalto",
        "endereco": "SDC Eixo Monumental, Lote 05",
        "bairro": "Eixo Monumental",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7909,
        "longitude": -47.8995,
    },
    "clube do choro brasília": {
        "local_nome": "Clube do Choro de Brasília",
        "endereco": "SDC Bloco G, Eixo Monumental",
        "bairro": "Eixo Monumental",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7915,
        "longitude": -47.8978,
    },
    "mané mercado águas claras": {
        "local_nome": "Mané Mercado Águas Claras",
        "endereco": "Av. Pau Brasil, Águas Claras",
        "bairro": "Águas Claras Sul",
        "regiao_administrativa": "Águas Claras",
        "latitude": -15.8398,
        "longitude": -48.0253,
    },
    "teatro royal tulip": {
        "local_nome": "Teatro Royal Tulip",
        "endereco": "SHTN Trecho 1 Conjunto 1B Bloco C",
        "bairro": "Setor Hoteleiro Norte",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7865,
        "longitude": -47.8340,
    },
    "teatro - unip": {
        "local_nome": "Teatro UNIP Brasília",
        "endereco": "SGAS 913 Conjunto B",
        "bairro": "Asa Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8233,
        "longitude": -47.9298,
    },
    "teatro carmen salles": {
        "local_nome": "Teatro Carmen Salles",
        "endereco": "SGAN 604 Módulo D",
        "bairro": "Asa Norte",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7725,
        "longitude": -47.8835,
    },
    "teatro católica - auditório central": {
        "local_nome": "Teatro Católica - Campus Taguatinga",
        "endereco": "QS 7 Lote 1, EPCT",
        "bairro": "Taguatinga Sul",
        "regiao_administrativa": "Taguatinga",
        "latitude": -15.8653,
        "longitude": -48.0317,
    },
    "teatro nacional - sala martins penna": {
        "local_nome": "Teatro Nacional Claudio Santoro - Sala Martins Penna",
        "endereco": "Setor Cultural Norte, Via N2",
        "bairro": "Plano Piloto",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7908,
        "longitude": -47.8804,
    },
    "espaco cultural caesb – águas claras": {
        "local_nome": "Espaço Cultural Caesb Águas Claras",
        "endereco": "Avenida Sibipiruna, Lote 1/2",
        "bairro": "Águas Claras",
        "regiao_administrativa": "Águas Claras",
        "latitude": -15.8385,
        "longitude": -48.0382,
    },
    "aabb - df": {
        "local_nome": "AABB Brasília",
        "endereco": "SCES Trecho 2 Conjunto 17/20",
        "bairro": "Setor de Clubes Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8115,
        "longitude": -47.8427,
    },
    "temporâneo": {
        "local_nome": "Temporâneo Espaço de Eventos",
        "endereco": "CLN 207 Bloco C",
        "bairro": "Asa Norte",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7530,
        "longitude": -47.8850,
    },
    "mancha verde": {
        "local_nome": "Espaço Mancha Verde Brasília",
        "endereco": "SIA Trecho 3, Lote 625",
        "bairro": "SIA",
        "regiao_administrativa": "SIA",
        "latitude": -15.8150,
        "longitude": -47.9500,
    },
    "bali park": {
        "local_nome": "Bali Park",
        "endereco": "Rodovia Lucena Roriz, Lago Corumbá IV, Luziânia",
        "bairro": "Entorno DF",
        "regiao_administrativa": "Entorno DF",
        "latitude": -16.2500,
        "longitude": -48.1500,
    },
}

EVENTOS_FALLBACK_BILHETERIA: list[dict[str, Any]] = [
    {
        "titulo": "Nelson Faria e Sandro Haick em Talking Standards",
        "data_raw": "28 de Novembro",
        "local": "CLUBE DO CHORO BRASÍLIA",
        "link": "/nelson-faria-e-sandro-haick-em-talking-standarts",
        "img": "https://s3.amazonaws.com/assets.bilheteriadigital/eventos/70686a.jpg",
    },
    {
        "titulo": "Forró do Mané",
        "data_raw": "29 de Novembro",
        "local": "Mané Mercado Águas Claras",
        "link": "/forro-do-mane",
        "img": "https://s3.amazonaws.com/assets.bilheteriadigital/eventos/71684a.jpg",
    },
    {
        "titulo": "De Vento em Popa – Aquarelas Brasileiras – Cores do Choro",
        "data_raw": "30 de Novembro",
        "local": "CLUBE DO CHORO BRASÍLIA",
        "link": "/de-vento-em-popa-cores-do-choro",
        "img": "https://s3.amazonaws.com/assets.bilheteriadigital/eventos/69115a.jpeg",
    },
    {
        "titulo": "Grande Show na Arena BRB Mané Garrincha",
        "data_raw": "06 de Dezembro",
        "local": "Arena - Mané Garrincha",
        "link": "/grande-show-arena-brb",
        "img": "https://s3.amazonaws.com/assets.bilheteriadigital/eventos/arena-brb.jpg",
    },
    {
        "titulo": "Espetáculo de Comédia no Ulysses Guimarães",
        "data_raw": "12 de Dezembro",
        "local": "CENTRO DE CONVENÇÕES ULYSSES",
        "link": "/espetaculo-comedia-ulysses",
        "img": "https://s3.amazonaws.com/assets.bilheteriadigital/eventos/ulysses.jpg",
    },
    {
        "titulo": "Festival de Teatro Musical no Royal Tulip",
        "data_raw": "19 de Dezembro",
        "local": "TEATRO ROYAL TULIP",
        "link": "/festival-teatro-royal-tulip",
        "img": "https://s3.amazonaws.com/assets.bilheteriadigital/eventos/royal-tulip.jpg",
    },
]


def _gerar_hash_conteudo(evento: dict[str, Any]) -> str:
    """Gera hash SHA-256 determinístico para garantir idempotência."""
    campos = [
        str(evento.get("nome_evento", "")),
        str(evento.get("data_inicio", "")),
        str(evento.get("hora_inicio", "")),
        str(evento.get("local_nome", "")),
        str(evento.get("url_evento", "")),
    ]
    payload = "|".join(campos).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _inferir_categoria(titulo: str) -> str:
    """Classifica a categoria do evento com base no título."""
    t = titulo.lower()
    if any(k in t for k in ["stand up", "stand-up", "comedia", "comédia", "humor", "teatro", "espetaculo", "espetáculo", "drama"]):
        return "Teatro & Comédia"
    if any(k in t for k in ["rock", "choro", "forro", "forró", "sertanejo", "musica", "música", "banda", "show", "acustico", "acústico", "tributo", "modão", "modao", "samba", "pagode", "jazz", "mpb"]):
        return "Show & Música"
    if any(k in t for k in ["festival", "festa", "reveillon", "réveillon", "carnaval", "balada"]):
        return "Festivais & Festas"
    return "Show & Cultura"


def _mapear_local(local_raw: str) -> dict[str, Any]:
    """Mapeia string de local da Bilheteria Digital para endereço e RA no DF."""
    chave = local_raw.strip().lower()
    for padrao, dados in LOCAIS_MAPEADOS.items():
        if padrao in chave or chave in padrao:
            return dict(dados)

    return {
        "local_nome": local_raw.strip(),
        "endereco": f"{local_raw.strip()}, Brasília - DF",
        "bairro": "Brasília",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7942,
        "longitude": -47.8822,
    }


def _calcular_data_evento(data_raw: str, ref_date: datetime | None = None) -> tuple[str, str, str, str, str]:
    """Converte 'DD de Mês' da Bilheteria Digital para ISO dates e dia da semana."""
    agora = ref_date or datetime.now()
    ano = agora.year

    m = re.search(r"(\d{1,2})\s+de\s+([A-Za-zçãéíóú]+)", data_raw, re.IGNORECASE)
    if not m:
        data_iso = agora.strftime("%Y-%m-%d")
        dia_semana = DIAS_SEMANA_PT[agora.weekday()]
        return data_iso, "20:00", data_iso, "23:00", dia_semana

    dia = int(m.group(1))
    mes_str = m.group(2).lower()
    mes = MESES_PT.get(mes_str, agora.month)

    # Se o mês informado for menor que o mês atual da referência, refere-se ao próximo ano
    if mes < agora.month:
        ano += 1

    try:
        dt = datetime(ano, mes, dia, 20, 0)
    except ValueError:
        dt = agora

    data_iso = dt.strftime("%Y-%m-%d")
    dia_semana = DIAS_SEMANA_PT[dt.weekday()]
    return data_iso, "20:00", data_iso, "23:00", dia_semana


def parse_html_bilheteria_digital(html: str) -> list[dict[str, Any]]:
    """Extrai lista de eventos estruturados do HTML da Bilheteria Digital."""
    pattern = re.compile(
        r"<a [^>]*href=\"(?P<link>[^\"]+)\"[^>]*>.*?"
        r"<figure[^>]*>\s*<img [^>]*src=\"(?P<img_url>[^\"]+)\".*?"
        r"<p class=\"titulo-evento-thumb\">(?P<titulo>[^<]+)</p>.*?"
        r"<p class=\"data-evento-thumb\">(?P<data>[^<]+)</p>.*?"
        r"<div class=\"local-box-evento\"[^>]*>(?P<local>[^<]+)</div>",
        re.DOTALL,
    )

    eventos_brutos: list[dict[str, Any]] = []
    for m in pattern.finditer(html):
        d = m.groupdict()
        eventos_brutos.append({
            "titulo": d["titulo"].strip(),
            "data_raw": d["data"].strip(),
            "local": d["local"].strip(),
            "link": d["link"].strip(),
            "img": d["img_url"].strip(),
        })

    return eventos_brutos


def coletar_eventos_bilheteria_digital(
    url: str | None = None,
    limite: int | None = None,
    usar_fallback: bool = True,
    ref_date: datetime | None = None,
) -> list[dict[str, Any]]:
    """Coleta eventos da Bilheteria Digital DF e normaliza nas 23 colunas canônicas."""
    target_url = url or URL_BILHETERIA_DIGITAL_DF
    agora = ref_date or datetime.now()
    coletado_em = agora.isoformat()
    raw_events: list[dict[str, Any]] = []

    try:
        req = urllib.request.Request(
            target_url,
            headers={
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
                "X-Requested-With": "XMLHttpRequest",
                "Accept": "text/html, */*",
            },
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
            raw_events = parse_html_bilheteria_digital(html)
            logger.info("Bilheteria Digital retornou %d eventos ao vivo", len(raw_events))
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        logger.warning("Falha ao acessar Bilheteria Digital (%s): %s", target_url, e)
        if usar_fallback:
            logger.info("Utilizando snapshot de fallback da Bilheteria Digital (RNF05)")
            raw_events = list(EVENTOS_FALLBACK_BILHETERIA)
        else:
            return []

    if not raw_events and usar_fallback:
        logger.info("Nenhum evento parseado; utilizando fallback da Bilheteria Digital (RNF05)")
        raw_events = list(EVENTOS_FALLBACK_BILHETERIA)

    if limite and limite > 0:
        raw_events = raw_events[:limite]

    eventos_normalizados: list[dict[str, Any]] = []
    for idx, raw in enumerate(raw_events, start=1):
        titulo = raw["titulo"]
        data_inicio, hora_inicio, data_fim, hora_fim, dia_semana = _calcular_data_evento(raw["data_raw"], ref_date=agora)
        local_info = _mapear_local(raw["local"])
        categoria = _inferir_categoria(titulo)

        link_raw = raw.get("link", "")
        url_evento = link_raw if link_raw.startswith("http") else f"{BASE_URL}{link_raw}"

        # Ingressos de bilheteria paga (a menos que explicitamente gratuito)
        gratuito = any(k in titulo.lower() for k in ["gratuito", "grátis", "entrada franca", "catraca livre"])
        preco_minimo = 0.0 if gratuito else None

        slug_evento = re.sub(r"[^a-z0-9]+", "-", titulo.lower()).strip("-")[:40]
        id_evento = f"bilheteria-{slug_evento}-{data_inicio}"

        registro: dict[str, Any] = {
            "id_evento": id_evento,
            "fonte": "bilheteria_digital",
            "nome_evento": titulo,
            "categoria": categoria,
            "data_inicio": data_inicio,
            "hora_inicio": hora_inicio,
            "data_fim": data_fim,
            "hora_fim": hora_fim,
            "dia_semana": dia_semana,
            "local_nome": local_info["local_nome"],
            "endereco": local_info["endereco"],
            "bairro": local_info["bairro"],
            "regiao_administrativa": local_info["regiao_administrativa"],
            "latitude": local_info["latitude"],
            "longitude": local_info["longitude"],
            "organizador": "Bilheteria Digital DF",
            "gratuito": gratuito,
            "preco_minimo": preco_minimo,
            "imagem_url": raw.get("img"),
            "url_evento": url_evento,
            "publicado": True,
            "hash_conteudo": "",
            "coletado_em": coletado_em,
        }
        registro["hash_conteudo"] = _gerar_hash_conteudo(registro)
        eventos_normalizados.append(registro)

    logger.info("Total de %d eventos normalizados da Bilheteria Digital", len(eventos_normalizados))
    return eventos_normalizados


def salvar_eventos_csv(eventos: list[dict[str, Any]], caminho_csv: Path | str) -> Path:
    """Salva eventos no formato CSV canônico de 23 colunas de forma atômica."""
    caminho = Path(caminho_csv)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temp_path = caminho.with_suffix(".csv.tmp")

    with open(temp_path, mode="w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUNAS_EVENTOS)
        writer.writeheader()
        for evt in eventos:
            linha = {col: evt.get(col, "") for col in COLUNAS_EVENTOS}
            if isinstance(linha["gratuito"], bool):
                linha["gratuito"] = str(linha["gratuito"]).lower()
            if linha["preco_minimo"] is None:
                linha["preco_minimo"] = ""
            writer.writerow(linha)

    temp_path.replace(caminho)
    logger.info("CSV salvo com sucesso: %s (%d registros)", caminho, len(eventos))
    return caminho


def salvar_eventos_json(eventos: list[dict[str, Any]], caminho_json: Path | str) -> Path:
    """Salva eventos no formato JSON canônico de forma atômica."""
    caminho = Path(caminho_json)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temp_path = caminho.with_suffix(".json.tmp")

    with open(temp_path, mode="w", encoding="utf-8") as f:
        json.dump(eventos, f, ensure_ascii=False, indent=2)

    temp_path.replace(caminho)
    logger.info("JSON salvo com sucesso: %s (%d registros)", caminho, len(eventos))
    return caminho


ROOT = Path(__file__).resolve().parents[2]


@dataclass
class MetricasBilheteriaDigital:
    """Métricas de observabilidade para a coleta da Bilheteria Digital DF."""

    executado_em: str = ""
    eventos_validos: int = 0
    total_coletados: int = 0
    total_duplicatas: int = 0
    total_gratuitos: int = 0
    total_shows_musica: int = 0
    total_teatros_comedia: int = 0
    usou_fallback: bool = False
    duracao_segundos: float = 0.0
    distribuicao_ra: dict[str, int] = field(default_factory=dict)
    distribuicao_categoria: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def coletar_eventos_bilheteria_com_metricas(
    permitir_fallback: bool = True,
    limite: int | None = None,
) -> tuple[list[dict[str, Any]], MetricasBilheteriaDigital]:
    """Coleta eventos da Bilheteria Digital com rastreamento de métricas e telemetria."""
    inicio_perf = time.perf_counter()
    agora_iso = datetime.now().isoformat(timespec="seconds")
    metricas = MetricasBilheteriaDigital(executado_em=agora_iso)

    eventos = coletar_eventos_bilheteria_digital(
        limite=limite,
        usar_fallback=permitir_fallback,
    )
    metricas.total_coletados = len(eventos)

    itens_validos: list[dict[str, Any]] = []
    vistos: set[str] = set()

    for ev in eventos:
        id_ev = ev["id_evento"]
        if id_ev in vistos:
            metricas.total_duplicatas += 1
            continue
        vistos.add(id_ev)

        if ev.get("gratuito"):
            metricas.total_gratuitos += 1
        cat = ev.get("categoria", "")
        if "Teatro" in cat or "Comédia" in cat:
            metricas.total_teatros_comedia += 1
        else:
            metricas.total_shows_musica += 1

        itens_validos.append(ev)

    metricas.eventos_validos = len(itens_validos)
    metricas.duracao_segundos = round(time.perf_counter() - inicio_perf, 3)
    metricas.distribuicao_ra = dict(Counter(it.get("regiao_administrativa", "Plano Piloto") for it in itens_validos))
    metricas.distribuicao_categoria = dict(Counter(it.get("categoria", "Show & Música") for it in itens_validos))

    return itens_validos, metricas


def _escrever_atomico(caminho: Path, conteudo: str) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temp = caminho.with_suffix(f"{caminho.suffix}.tmp.{os.getpid()}")
    try:
        temp.write_text(conteudo, encoding="utf-8-sig" if caminho.suffix == ".csv" else "utf-8")
        temp.replace(caminho)
    except Exception:
        if temp.exists():
            temp.unlink(missing_ok=True)
        raise


def salvar_csv_bilheteria(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    if caminho is None:
        caminho = ROOT / "dados" / "scraper" / "eventos_bilheteria_digital.csv"
    import io

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=COLUNAS_EVENTOS, extrasaction="ignore")
    writer.writeheader()
    for ev in eventos:
        writer.writerow(ev)
    _escrever_atomico(caminho, output.getvalue())
    return caminho


def salvar_json_bilheteria(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    if caminho is None:
        caminho = ROOT / "dados" / "scraper" / "eventos_bilheteria_digital.json"
    conteudo = json.dumps(eventos, ensure_ascii=False, indent=2)
    _escrever_atomico(caminho, conteudo)
    return caminho


def salvar_metricas_bilheteria(metricas: MetricasBilheteriaDigital, caminho: Path | None = None) -> Path:
    if caminho is None:
        caminho = ROOT / "dados" / "scraper" / "eventos_bilheteria_digital_metricas.json"
    conteudo = json.dumps(metricas.to_dict(), ensure_ascii=False, indent=2)
    _escrever_atomico(caminho, conteudo)
    return caminho


def main() -> int:
    """Ponto de entrada de linha de comando."""
    parser = argparse.ArgumentParser(description="Coletor Bilheteria Digital Brasília (Shows & Teatros)")
    parser.add_argument("--csv", default="dados/scraper/eventos_bilheteria_digital.csv", help="Caminho do CSV de saída")
    parser.add_argument("--json", default="dados/scraper/eventos_bilheteria_digital.json", help="Caminho do JSON de saída")
    parser.add_argument("--limite", type=int, default=None, help="Limite de eventos a coletar")
    parser.add_argument("--sem-fallback", action="store_true", help="Desativa fallback RNF05 se offline")
    args = parser.parse_args()

    eventos = coletar_eventos_bilheteria_digital(
        limite=args.limite,
        usar_fallback=not args.sem_fallback,
    )

    if not eventos:
        logger.warning("Nenhum evento encontrado.")
        return 1

    salvar_eventos_csv(eventos, args.csv)
    salvar_eventos_json(eventos, args.json)
    print(f"Sucesso: {len(eventos)} eventos coletados da Bilheteria Digital DF.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
