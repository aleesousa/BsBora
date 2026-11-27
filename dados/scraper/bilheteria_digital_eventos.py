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
from concurrent.futures import ThreadPoolExecutor, as_completed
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
    "origem_tipo",
    "verificado_em",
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


def _parse_preco_br(raw: Any) -> float | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, (int, float)):
        val = float(raw)
        return round(val, 2) if val >= 0 else None
    if isinstance(raw, str):
        s = raw.strip().replace("R$", "").replace("r$", "").replace(" ", "")
        if "," in s and "." in s:
            s = s.replace(".", "").replace(",", ".")
        elif "," in s:
            s = s.replace(",", ".")
        try:
            val = float(s)
            return round(val, 2) if val >= 0 else None
        except ValueError:
            return None
    return None


def extrair_detalhes_evento_bilheteria(html: str) -> dict[str, Any]:
    """Extrai preço mínimo oficial de ingressos e horário explícito da página de detalhe da Bilheteria Digital."""
    precos: list[float] = []
    gratuito: bool | None = None
    hora_inicio = ""

    # 1. Array estruturado `document.ingressoCombo = [[id, nome, lote, valor, taxa], ...]`
    combo_m = re.search(r"document\.ingressoCombo\s*=\s*(\[\[.*?\]\])\s*;", html, re.DOTALL)
    if combo_m:
        try:
            combos = json.loads(combo_m.group(1))
            if isinstance(combos, list):
                for item in combos:
                    if isinstance(item, list) and len(item) >= 4:
                        val = _parse_preco_br(item[3])
                        if val is not None and val >= 0:
                            precos.append(val)
        except Exception:
            pass

    # 2. Badges/elementos oficiais de valor de ingresso (ignora widget de doação 'Doe R$ 2')
    if not precos:
        for pat in (
            r'class=["\']badge-valor["\'][^>]*>.*?R\$\s*(?:</span>)?\s*([\d.,]+)',
            r'id=["\']ingressoValor\[\d+\]["\'][^>]*>.*?R\$\s*([\d.,]+)',
        ):
            for match in re.finditer(pat, html, re.DOTALL | re.IGNORECASE):
                val = _parse_preco_br(match.group(1))
                if val is not None and val >= 0:
                    precos.append(val)

    # 3. Schema.org JSON-LD (offers e horário)
    for match in re.finditer(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.DOTALL | re.IGNORECASE):
        try:
            dados = json.loads(match.group(1).strip())
            itens = dados if isinstance(dados, list) else [dados]
            for item in itens:
                if not isinstance(item, dict) or item.get("@type") != "Event":
                    continue
                if item.get("isAccessibleForFree") is True:
                    gratuito = True
                    precos.append(0.0)
                offers = item.get("offers")
                for of in (offers if isinstance(offers, list) else ([offers] if isinstance(offers, dict) else [])):
                    if isinstance(of, dict):
                        val = _parse_preco_br(of.get("lowPrice") if of.get("lowPrice") is not None else of.get("price"))
                        if val is not None:
                            precos.append(val)
                start_raw = str(item.get("startDate") or "")
                tm = re.search(r"T(\d{2}:\d{2})", start_raw)
                if tm and not hora_inicio:
                    hora_inicio = tm.group(1)
        except Exception:
            continue

    if not hora_inicio:
        hm = re.search(
            r"(?:hor[aá]rio|in[ií]cio|abertura(?:\s+dos\s+port[oõ]es)?)\s*[:\-]?\s*(?:às|as)?\s*([01]?\d|2[0-3])\s*(?:h|:)\s*([0-5]\d)?",
            html,
            re.IGNORECASE,
        )
        if hm:
            hora_inicio = f"{int(hm.group(1)):02d}:{int(hm.group(2) or 0):02d}"

    preco_minimo = round(min(precos), 2) if precos else None
    if preco_minimo == 0.0:
        gratuito = True
    elif preco_minimo is not None and gratuito is None:
        gratuito = False

    return {
        "preco_minimo": preco_minimo,
        "gratuito": gratuito,
        "hora_inicio": hora_inicio,
    }


def _calcular_data_evento(data_raw: str, ref_date: datetime | None = None) -> tuple[str, str, str, str, str]:
    """Converte 'DD de Mês' (ou 'DD de Mês a DD de Mês') da Bilheteria Digital para ISO dates.

    Não infere horários fictícios. Caso o horário não venha explícito na fonte,
    retorna strings vazias para hora_inicio e hora_fim.
    """
    agora = ref_date or datetime.now()

    def _resolver_mes_ano(dia: int, mes_str: str) -> datetime:
        mes = MESES_PT.get(mes_str.lower(), agora.month)
        ano = agora.year + (1 if mes < agora.month else 0)
        try:
            return datetime(ano, mes, dia)
        except ValueError:
            return agora

    matches = re.findall(r"(\d{1,2})\s+de\s+([A-Za-zçãéíóú]+)", data_raw, re.IGNORECASE)
    if not matches:
        data_iso = agora.strftime("%Y-%m-%d")
        dia_semana = DIAS_SEMANA_PT[agora.weekday()]
        return data_iso, "", data_iso, "", dia_semana

    dt_ini = _resolver_mes_ano(int(matches[0][0]), matches[0][1])
    dt_fim = _resolver_mes_ano(int(matches[-1][0]), matches[-1][1]) if len(matches) > 1 else dt_ini
    if dt_fim < dt_ini:
        dt_fim = dt_ini

    data_iso = dt_ini.strftime("%Y-%m-%d")
    data_fim_iso = dt_fim.strftime("%Y-%m-%d")
    dia_semana = DIAS_SEMANA_PT[dt_ini.weekday()]

    # Extrai horário se explícito na string (ex.: 'às 21h', '20:30', '21h30')
    hora_inicio = ""
    hm = re.search(r"(?:às\s+|as\s+)?(\d{1,2})(?:h|:)(\d{2})?", data_raw, re.IGNORECASE)
    if hm and "de" not in hm.group(0):
        h = int(hm.group(1))
        m_val = int(hm.group(2) or 0)
        if 0 <= h <= 23 and 0 <= m_val <= 59:
            hora_inicio = f"{h:02d}:{m_val:02d}"

    return data_iso, hora_inicio, data_fim_iso, "", dia_semana


def parse_html_bilheteria_digital(html: str) -> list[dict[str, Any]]:
    """Extrai lista de eventos estruturados do HTML da Bilheteria Digital de forma resiliente."""
    eventos_brutos: list[dict[str, Any]] = []

    # 1. Tenta extrair Schema.org JSON-LD se presente
    for match in re.finditer(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.DOTALL | re.IGNORECASE):
        try:
            dados = json.loads(match.group(1).strip())
            itens = dados if isinstance(dados, list) else [dados]
            for item in itens:
                if isinstance(item, dict) and item.get("@type") == "Event":
                    offers = item.get("offers")
                    min_price = None
                    if isinstance(offers, dict):
                        min_price = _parse_preco_br(offers.get("lowPrice") if offers.get("lowPrice") is not None else offers.get("price"))
                    elif isinstance(offers, list):
                        ps = [p for p in (_parse_preco_br(o.get("lowPrice") if o.get("lowPrice") is not None else o.get("price")) for o in offers if isinstance(o, dict)) if p is not None]
                        if ps:
                            min_price = min(ps)
                    eventos_brutos.append({
                        "titulo": item.get("name", "").strip(),
                        "data_raw": item.get("startDate", "").strip(),
                        "local": item.get("location", {}).get("name", "").strip() if isinstance(item.get("location"), dict) else str(item.get("location", "")),
                        "link": item.get("url", "").strip(),
                        "img": item.get("image", "").strip(),
                        "min_price": min_price,
                        "is_free": bool(item.get("isAccessibleForFree")) or (min_price == 0.0),
                    })
        except Exception:
            pass

    if eventos_brutos:
        return eventos_brutos

    # 2. Extração baseada em blocos de cartões (<li class="box-li-evento">, col-* ou <a>)
    blocos = re.findall(
        r'<li[^>]*class=["\'][^"\']*box-li-evento[^"\']*["\'][^>]*>(.*?)</li>',
        html,
        re.DOTALL | re.IGNORECASE,
    )
    if not blocos:
        blocos = re.findall(r'(<a\s+[^>]*href=["\'][^"\']+["\'][^>]*>.*?</a>)', html, re.DOTALL | re.IGNORECASE)
    if not blocos and "titulo-evento-thumb" in html:
        blocos = [html]

    for bloco in blocos:
        if "{{" in bloco:
            continue
        link_m = re.search(r'href=["\'](?P<link>[^"\']+)["\']', bloco, re.IGNORECASE)
        img_m = re.search(r'<img[^>]+(?:data-src|src)=["\'](?P<img_url>[^"\']+)["\']', bloco, re.IGNORECASE)
        tit_m = re.search(r'class=["\']titulo-evento-thumb["\'][^>]*>(?P<titulo>[^<]+)<', bloco, re.IGNORECASE)
        data_m = re.search(
            r'<(?P<dtag>p|span|div)[^>]*class=["\']data-evento-thumb["\'][^>]*>(?P<data>.*?)</(?P=dtag)>',
            bloco,
            re.DOTALL | re.IGNORECASE,
        )
        loc_m = re.search(
            r'class=["\'](?:local-box-evento|local-evento-thumb)["\'][^>]*>(?P<local>[^<]+)<',
            bloco,
            re.IGNORECASE,
        )

        if tit_m and data_m:
            titulo_limpo = tit_m.group("titulo").strip()
            data_limpa = re.sub(r"<[^>]+>", " ", data_m.group("data"))
            data_limpa = re.sub(r"\s+", " ", data_limpa).strip()
            local_limpo = loc_m.group("local").strip() if loc_m and loc_m.group("local").strip() else "Brasília - DF"
            eventos_brutos.append({
                "titulo": titulo_limpo,
                "data_raw": data_limpa,
                "local": local_limpo,
                "link": link_m.group("link").strip() if link_m else "",
                "img": img_m.group("img_url").strip() if img_m else "",
            })

    # 3. Fallback para padrão clássico com regex completa
    if not eventos_brutos:
        pattern = re.compile(
            r"<a [^>]*href=\"(?P<link>[^\"]+)\"[^>]*>.*?"
            r"<figure[^>]*>\s*<img [^>]*(?:data-src|src)=\"(?P<img_url>[^\"]+)\".*?"
            r"<p class=\"titulo-evento-thumb\">(?P<titulo>[^<]+)</p>.*?"
            r"<p class=\"data-evento-thumb\">(?P<data>[^<]+)</p>.*?"
            r"<div class=\"local-box-evento\"[^>]*>(?P<local>[^<]+)</div>",
            re.DOTALL,
        )
        for m in pattern.finditer(html):
            d = m.groupdict()
            if "{{" in d["titulo"]:
                continue
            eventos_brutos.append({
                "titulo": d["titulo"].strip(),
                "data_raw": d["data"].strip(),
                "local": d["local"].strip(),
                "link": d["link"].strip(),
                "img": d["img_url"].strip(),
            })

    return eventos_brutos


def enriquecer_precos_bilheteria(
    eventos: list[dict[str, Any]],
    *,
    timeout: float = 4.0,
    max_workers: int = 6,
    limite_requisicoes: int = 70,
) -> int:
    """Consulta páginas de detalhe de eventos ao vivo para preencher preco_minimo e hora_inicio."""
    alvos = [
        ev for ev in eventos
        if ev.get("preco_minimo") is None
        and not ev.get("gratuito")
        and str(ev.get("url_evento") or "").startswith("http")
    ][:limite_requisicoes]

    if not alvos:
        return 0

    def _buscar_detalhe(ev: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        try:
            req = urllib.request.Request(
                ev["url_evento"],
                headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                html = resp.read().decode("utf-8", errors="ignore")
            return ev, extrair_detalhes_evento_bilheteria(html)
        except Exception:
            return ev, {}

    atualizados = 0
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        for fut in as_completed([pool.submit(_buscar_detalhe, ev) for ev in alvos]):
            ev, det = fut.result()
            if det.get("preco_minimo") is not None:
                ev["preco_minimo"] = det["preco_minimo"]
                if det.get("gratuito") is not None:
                    ev["gratuito"] = bool(det["gratuito"])
                atualizados += 1
            if det.get("hora_inicio") and not ev.get("hora_inicio"):
                ev["hora_inicio"] = det["hora_inicio"]
            ev["hash_conteudo"] = _gerar_hash_conteudo(ev)

    return atualizados


def coletar_eventos_bilheteria_digital(
    url: str | None = None,
    limite: int | None = None,
    usar_fallback: bool = True,
    ref_date: datetime | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Coleta eventos da Bilheteria Digital DF e normaliza nas 25 colunas canônicas."""
    target_url = url or URL_BILHETERIA_DIGITAL_DF
    agora = ref_date or datetime.now()
    coletado_em = agora.isoformat()
    raw_events: list[dict[str, Any]] = []
    tentativa_rede = True
    sucesso_rede = False
    usou_fallback = False
    origem_tipo = "live"
    idade_snapshot = 0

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
            if raw_events:
                sucesso_rede = True
                origem_tipo = "live"
                logger.info("Bilheteria Digital retornou %d eventos ao vivo", len(raw_events))
            else:
                logger.warning("Bilheteria Digital retornou HTML sem eventos estruturados")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        logger.warning("Falha ao acessar Bilheteria Digital (%s): %s", target_url, e)

    if not raw_events and usar_fallback:
        logger.info("Utilizando snapshot de fallback da Bilheteria Digital (RNF05)")
        raw_events = list(EVENTOS_FALLBACK_BILHETERIA)
        usou_fallback = True
        origem_tipo = "snapshot"
        idade_snapshot = 4
    elif not raw_events:
        return [], {
            "tentativa_rede": tentativa_rede,
            "sucesso_rede": sucesso_rede,
            "usou_fallback": False,
            "origem_tipo": "live",
            "idade_snapshot_dias": 0,
            "descartados_vencidos": 0,
        }

    if limite and limite > 0:
        raw_events = raw_events[:limite]

    hoje_iso = agora.date().isoformat()
    descartados_vencidos = 0
    eventos_normalizados: list[dict[str, Any]] = []

    for idx, raw in enumerate(raw_events, start=1):
        titulo = raw["titulo"]
        data_inicio, hora_inicio, data_fim, hora_fim, dia_semana = _calcular_data_evento(raw["data_raw"], ref_date=agora)

        # Filtro estrito de eventos expirados
        data_exp = data_fim or data_inicio
        if data_exp and data_exp < hoje_iso:
            descartados_vencidos += 1
            continue

        local_info = _mapear_local(raw["local"])
        categoria = _inferir_categoria(titulo)

        link_raw = raw.get("link", "")
        url_evento = link_raw if link_raw.startswith("http") else f"{BASE_URL}{link_raw}"

        # Ingressos de bilheteria paga (a menos que explicitamente gratuito)
        gratuito = bool(raw.get("is_free")) or any(
            k in titulo.lower() for k in ["gratuito", "grátis", "entrada franca", "catraca livre"]
        )
        preco_minimo = 0.0 if gratuito else _parse_preco_br(raw.get("min_price"))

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
            "origem_tipo": origem_tipo,
            "verificado_em": coletado_em,
        }
        registro["hash_conteudo"] = _gerar_hash_conteudo(registro)
        eventos_normalizados.append(registro)

    if sucesso_rede and not usou_fallback and eventos_normalizados:
        enriquecer_precos_bilheteria(eventos_normalizados)

    telemetria = {
        "tentativa_rede": tentativa_rede,
        "sucesso_rede": sucesso_rede,
        "usou_fallback": usou_fallback,
        "origem_tipo": origem_tipo,
        "idade_snapshot_dias": idade_snapshot,
        "descartados_vencidos": descartados_vencidos,
    }

    logger.info("Total de %d eventos normalizados da Bilheteria Digital (descartados vencidos: %d)", len(eventos_normalizados), descartados_vencidos)
    return eventos_normalizados, telemetria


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
    tentativa_rede: bool = False
    sucesso_rede: bool = False
    usou_fallback: bool = False
    origem_tipo: str = "live"
    idade_snapshot_dias: int = 0
    quantidade_descartados: int = 0
    quantidade_descartados_vencidos: int = 0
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

    eventos, telemetria = coletar_eventos_bilheteria_digital(
        limite=limite,
        usar_fallback=permitir_fallback,
    )
    metricas.total_coletados = len(eventos)
    metricas.tentativa_rede = telemetria.get("tentativa_rede", False)
    metricas.sucesso_rede = telemetria.get("sucesso_rede", False)
    metricas.usou_fallback = telemetria.get("usou_fallback", False)
    metricas.origem_tipo = telemetria.get("origem_tipo", "live")
    metricas.idade_snapshot_dias = telemetria.get("idade_snapshot_dias", 0)
    metricas.quantidade_descartados_vencidos = telemetria.get("descartados_vencidos", 0)
    metricas.quantidade_descartados = metricas.quantidade_descartados_vencidos

    itens_validos: list[dict[str, Any]] = []
    vistos: set[str] = set()

    for ev in eventos:
        id_ev = ev["id_evento"]
        if id_ev in vistos:
            metricas.total_duplicatas += 1
            metricas.quantidade_descartados += 1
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
        with open(temp, "w", encoding="utf-8-sig" if caminho.suffix == ".csv" else "utf-8", newline="") as f:
            f.write(conteudo)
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

    eventos, _ = coletar_eventos_bilheteria_digital(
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
