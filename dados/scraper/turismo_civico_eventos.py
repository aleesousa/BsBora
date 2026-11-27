"""Coletor e gerador de eventos de Turismo Cívico e Solenidades Públicas Candangas.

Este módulo cataloga e projeta solenidades cívicas, visitas oficiais a palácios
e memoriais históricos pioneiros de Brasília e do Distrito Federal (Praça dos
Três Poderes, Itamaraty, Congresso Nacional, Catetinho, Museu Vivo da Memória Candanga).

Compatível com o contrato unificado de 23 colunas (COLUNAS_EVENTOS) e RNF05.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import os
import sys
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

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

ATRATIVOS_CIVICOS: list[dict[str, Any]] = [
    {
        "slug": "troca-da-bandeira-nacional",
        "nome_evento": "Solenidade da Troca da Bandeira Nacional na Praça dos Três Poderes",
        "categoria": "Turismo Cívico & Solenidades",
        "tipo_data": "primeiro_domingo",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "09:30",
        "hora_fim": "12:00",
        "local_nome": "Praça dos Três Poderes",
        "endereco": "Praça dos Três Poderes, Eixo Monumental Leste",
        "bairro": "Zona Cívico-Administrativa",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8005,
        "longitude": -47.8645,
        "organizador": "Ministério da Defesa e Forças Armadas do Brasil",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1518998053901-5348d3961a04?w=800&q=80",
        "url_evento": "https://www.gov.br/defesa/pt-br/assuntos/solenidades/troca-da-bandeira",
        "descricao": (
            "Cerimônia cívica solene realizada no mastro especial de 100 metros da Praça dos Três Poderes. "
            "Revezamento mensal entre Marinha, Exército, Aeronáutica e PMDF/CBMDF, com desfile de tropas, "
            "tiros de salva de canhão e execução do Hino à Bandeira e Hino Nacional por banda militar."
        ),
    },
    {
        "slug": "visita-guiada-palacio-itamaraty",
        "nome_evento": "Visita Institucional Guiada ao Palácio do Itamaraty",
        "categoria": "Turismo Cívico & Solenidades",
        "tipo_data": "fim_de_semana",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "09:00",
        "hora_fim": "16:30",
        "local_nome": "Palácio do Itamaraty (MRE)",
        "endereco": "Esplanada dos Ministérios, Bloco H",
        "bairro": "Zona Cívico-Administrativa",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8000,
        "longitude": -47.8675,
        "organizador": "Ministério das Relações Exteriores",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1518998053901-5348d3961a04?w=800&q=80",
        "url_evento": "https://www.gov.br/mre/pt-br/canais_atendimento/visite-o-itamaraty",
        "descricao": (
            "Visitação guiada pelos salões nobres da diplomacia brasileira. Projetado por Oscar Niemeyer "
            "com jardins suspensos de Burle Marx, escultura Meteoro de Bruno Giorgi e painéis de Athos Bulcão."
        ),
    },
    {
        "slug": "visita-institucional-congresso-nacional",
        "nome_evento": "Visita Guiada ao Palácio do Congresso Nacional",
        "categoria": "Turismo Cívico & Solenidades",
        "tipo_data": "fim_de_semana",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "09:00",
        "hora_fim": "17:30",
        "local_nome": "Palácio do Congresso Nacional",
        "endereco": "Praça dos Três Poderes, Eixo Monumental",
        "bairro": "Zona Cívico-Administrativa",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7991,
        "longitude": -47.8641,
        "organizador": "Câmara dos Deputados e Senado Federal",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1518998053901-5348d3961a04?w=800&q=80",
        "url_evento": "https://www.congressonacional.leg.br/visite",
        "descricao": (
            "Roteiro guiado pelos plenários da Câmara dos Deputados e do Senado Federal, Salão Negro, "
            "Salão Verde e Salão Nobre com obras históricas de Di Cavalcanti, Marianne Peretti e Athos Bulcão."
        ),
    },
    {
        "slug": "visitacao-palacio-planalto-alvorada",
        "nome_evento": "Visitação Pública Dominical aos Palácios Presidenciais",
        "categoria": "Turismo Cívico & Solenidades",
        "tipo_data": "fim_de_semana",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "09:30",
        "hora_fim": "14:00",
        "local_nome": "Palácio do Planalto e Palácio da Alvorada",
        "endereco": "Praça dos Três Poderes / Península dos Ministros",
        "bairro": "Plano Piloto / Lago Paranoá",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7990,
        "longitude": -47.8600,
        "organizador": "Presidência da República",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1518998053901-5348d3961a04?w=800&q=80",
        "url_evento": "https://www.gov.br/planalto/pt-br/conheca-o-planalto/visite",
        "descricao": (
            "Visitação pública aos palácios projetados por Oscar Niemeyer. Oportunidade de conhecer "
            "o Gabinete Presidencial, rampa cerimonial e o Palácio da Alvorada à beira do Lago Paranoá."
        ),
    },
    {
        "slug": "museu-vivo-memoria-candanga",
        "nome_evento": "Visita Histórica ao Museu Vivo da Memória Candanga",
        "categoria": "História & Patrimônio Candango",
        "tipo_data": "fim_de_semana",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "09:00",
        "hora_fim": "17:00",
        "local_nome": "Museu Vivo da Memória Candanga",
        "endereco": "SPMN Lote D, Núcleo Bandeirante",
        "bairro": "Núcleo Bandeirante",
        "regiao_administrativa": "Núcleo Bandeirante",
        "latitude": -15.8670,
        "longitude": -47.9622,
        "organizador": "Secretaria de Cultura e Economia Criativa do DF",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1513364776144-60967b0f800f?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Antigo Hospital Juscelino Kubitschek de Oliveira (HJKO), preserva as casas originais de madeira "
            "de 1956 onde os primeiros operários e pioneiros candangos foram acolhidos. Oficinas de gravura, tecelagem e bosque arborizado."
        ),
    },
    {
        "slug": "museu-do-catetinho-palacio-tabuas",
        "nome_evento": "Passeio Histórico no Catetinho - O Palácio de Tábuas de JK",
        "categoria": "História & Patrimônio Candango",
        "tipo_data": "fim_de_semana",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "09:00",
        "hora_fim": "17:00",
        "local_nome": "Museu do Catetinho",
        "endereco": "Rodovia BR-040, km 0 - Park Way",
        "bairro": "Setor de Mansões Park Way",
        "regiao_administrativa": "Park Way",
        "latitude": -15.9525,
        "longitude": -47.9897,
        "organizador": "Secretaria de Cultura e Economia Criativa do DF",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1448375240586-882707db888b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Primeira residência oficial de Juscelino Kubitschek no Planalto Central (1956). Construída "
            "em madeira rústica em apenas dez dias. Tombada pelo IPHAN, preserva o mobiliário original e a nascente Bica d'Água."
        ),
    },
    {
        "slug": "panteao-da-patria-livro-de-aco",
        "nome_evento": "Visita ao Panteão da Pátria e Livro dos Heróis e Heroínas da Pátria",
        "categoria": "Turismo Cívico & Solenidades",
        "tipo_data": "fim_de_semana",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "09:00",
        "hora_fim": "18:00",
        "local_nome": "Panteão da Pátria Tancredo Neves",
        "endereco": "Praça dos Três Poderes, Eixo Monumental",
        "bairro": "Zona Cívico-Administrativa",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8012,
        "longitude": -47.8638,
        "organizador": "Secretaria de Cultura e Economia Criativa do DF",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1518998053901-5348d3961a04?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Monumento em forma de pomba na Praça dos Três Poderes. Abriga a Pira da Pátria, o vitral "
            "monumental de Marianne Peretti, mural de Athos Bulcão e o Livro de Aço com os heróis da pátria."
        ),
    },
    {
        "slug": "memorial-jk-acervo-historico",
        "nome_evento": "Exposição e Cripta Memorial JK",
        "categoria": "História & Patrimônio Candango",
        "tipo_data": "fim_de_semana",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "09:00",
        "hora_fim": "18:00",
        "local_nome": "Memorial JK",
        "endereco": "Eixo Monumental, Praça do Cruzeiro",
        "bairro": "Eixo Monumental Oeste",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7839,
        "longitude": -47.9133,
        "organizador": "Fundação Memorial JK",
        "gratuito": False,
        "preco_minimo": 5.0,
        "imagem_url": "https://images.unsplash.com/photo-1513364776144-60967b0f800f?w=800&q=80",
        "url_evento": "http://www.memorialjk.com.br",
        "descricao": (
            "Mausoléu e centro cultural projetado por Oscar Niemeyer com a câmara mortuária de Juscelino Kubitschek. "
            "Acervo pessoal de fotos, vestimentas, biblioteca particular de JK e obras de Marianne Peretti e Honório Peçanha."
        ),
    },
    {
        "slug": "mirante-torre-de-tv-fonte-luminosa",
        "nome_evento": "Mirante Panorâmico da Torre de TV e Show das Águas",
        "categoria": "Turismo Cívico & Solenidades",
        "tipo_data": "fim_de_semana",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "09:00",
        "hora_fim": "20:00",
        "local_nome": "Mirante da Torre de TV de Brasília",
        "endereco": "SDC Eixo Monumental, Setor Hoteleiro",
        "bairro": "Eixo Monumental",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7903,
        "longitude": -47.8929,
        "organizador": "Secretaria de Turismo do DF",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1506744038136-46273834b3fb?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Vista panorâmica de 360 graus a 75 metros de altura no coração de Brasília, "
            "acompanhado do espetáculo de som e luzes na Fonte Luminosa da Torre de TV ao entardecer."
        ),
    },
    {
        "slug": "catedral-metropolitana-brasilia",
        "nome_evento": "Visita Arquitetônica à Catedral Metropolitana Nossa Senhora Aparecida",
        "categoria": "Turismo Cívico & Solenidades",
        "tipo_data": "fim_de_semana",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "08:00",
        "hora_fim": "17:00",
        "local_nome": "Catedral Metropolitana de Brasília",
        "endereco": "Esplanada dos Ministérios, Lote 12",
        "bairro": "Zona Cívico-Administrativa",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7983,
        "longitude": -47.8756,
        "organizador": "Arquidiocese de Brasília / Patrimônio IPHAN",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1518998053901-5348d3961a04?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Obra-prima de Oscar Niemeyer com 16 colunas curvas de concreto, vitrais de Marianne Peretti, "
            "esculturas dos Evangelistas por Alfredo Ceschiatti e anjos suspensos na nave principal."
        ),
    },
    {
        "slug": "museu-nacional-da-republica",
        "nome_evento": "Circuito de Exposições no Museu Nacional da República",
        "categoria": "Turismo Cívico & Solenidades",
        "tipo_data": "fim_de_semana",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "09:00",
        "hora_fim": "18:30",
        "local_nome": "Museu Nacional da República",
        "endereco": "Setor Cultural Sul, Lote 2, Esplanada dos Ministérios",
        "bairro": "Zona Cívico-Administrativa",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7975,
        "longitude": -47.8781,
        "organizador": "Secretaria de Cultura e Economia Criativa do DF",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1518998053901-5348d3961a04?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Icônica cúpula branca de Oscar Niemeyer no Complexo Cultural da República, recebendo exposições "
            "nacionais e internacionais de artes visuais, fotografia e design com acesso gratuito."
        ),
    },
    {
        "slug": "memorial-dos-povos-indigenas",
        "nome_evento": "Visitação ao Memorial dos Povos Indígenas e Acervo Etnográfico",
        "categoria": "História & Patrimônio Candango",
        "tipo_data": "fim_de_semana",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "09:00",
        "hora_fim": "17:00",
        "local_nome": "Memorial dos Povos Indígenas",
        "endereco": "Eixo Monumental Oeste, Praça do Buriti (em frente ao Memorial JK)",
        "bairro": "Eixo Monumental Oeste",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7825,
        "longitude": -47.9125,
        "organizador": "Secretaria de Cultura e Economia Criativa do DF",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1513364776144-60967b0f800f?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Edifício circular inspirado em maloca indígena Yanomami, com acervo de artesanato, arte plumária, "
            "instrumentos musicais e objetos cerimoniais de diversos povos originários do Brasil."
        ),
    },
    {
        "slug": "casa-do-cantador-ceilandia",
        "nome_evento": "Visitação e Poesia Popular na Casa do Cantador de Ceilândia",
        "categoria": "História & Patrimônio Candango",
        "tipo_data": "fim_de_semana",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "09:00",
        "hora_fim": "17:00",
        "local_nome": "Casa do Cantador",
        "endereco": "QNN 32, Área Especial G, Ceilândia Sul",
        "bairro": "Ceilândia Sul",
        "regiao_administrativa": "Ceilândia",
        "latitude": -15.8294,
        "longitude": -48.1172,
        "organizador": "Secretaria de Cultura e Economia Criativa do DF",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Palácio da Poesia Popular projetado por Oscar Niemeyer em Ceilândia, dedicado ao repente, "
            "literatura de cordel, viola nordestina e memória dos trabalhadores que construíram Brasília."
        ),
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


def _calcular_proximo_primeiro_domingo(ref_date: datetime) -> datetime:
    """Calcula a data do próximo primeiro domingo do mês (atual ou seguinte)."""
    # Se hoje é o primeiro domingo ou antes dele no mês corrente
    ano = ref_date.year
    mes = ref_date.month

    # Primeiro dia do mês atual
    primeiro_dia = datetime(ano, mes, 1, 9, 30)
    # Encontra o primeiro domingo do mês atual
    dias_ate_domingo = (6 - primeiro_dia.weekday()) % 7
    primeiro_domingo = primeiro_dia + timedelta(days=dias_ate_domingo)

    # Se a data de referência já passou do primeiro domingo do mês atual, avança para o próximo mês
    if ref_date.date() > primeiro_domingo.date():
        if mes == 12:
            ano += 1
            mes = 1
        else:
            mes += 1
        primeiro_dia_prox = datetime(ano, mes, 1, 9, 30)
        dias_prox = (6 - primeiro_dia_prox.weekday()) % 7
        primeiro_domingo = primeiro_dia_prox + timedelta(days=dias_prox)

    return primeiro_domingo


def _calcular_proximo_dia_semana(ref_date: datetime, dia_semana_alvo: int) -> datetime:
    """Calcula a data do próximo dia da semana especificado (0=segunda ... 6=domingo)."""
    dias_a_frente = (dia_semana_alvo - ref_date.weekday()) % 7
    if dias_a_frente == 0 and ref_date.hour >= 20:
        dias_a_frente = 7
    return ref_date + timedelta(days=dias_a_frente)


def coletar_eventos_turismo_civico(
    ref_date: datetime | None = None,
    limite: int | None = None,
) -> list[dict[str, Any]]:
    """Gera eventos de Turismo Cívico e Solenidades de Brasília com datas dinâmicas."""
    agora = ref_date or datetime.now()
    coletado_em = agora.isoformat()

    eventos: list[dict[str, Any]] = []

    for item in ATRATIVOS_CIVICOS:
        if item.get("tipo_data") == "primeiro_domingo":
            dt_alvo = _calcular_proximo_primeiro_domingo(agora)
        else:
            dia_alvo = item.get("dia_semana_alvo", 5)
            dt_alvo = _calcular_proximo_dia_semana(agora, dia_alvo)

        data_iso = dt_alvo.strftime("%Y-%m-%d")
        dia_semana = DIAS_SEMANA_PT[dt_alvo.weekday()]

        slug = item["slug"]
        id_evento = f"civico-{slug}-{data_iso}"

        registro: dict[str, Any] = {
            "id_evento": id_evento,
            "fonte": "turismo_civico",
            "nome_evento": item["nome_evento"],
            "categoria": item["categoria"],
            "data_inicio": data_iso,
            "hora_inicio": item["hora_inicio"],
            "data_fim": data_iso,
            "hora_fim": item["hora_fim"],
            "dia_semana": dia_semana,
            "local_nome": item["local_nome"],
            "endereco": item["endereco"],
            "bairro": item["bairro"],
            "regiao_administrativa": item["regiao_administrativa"],
            "latitude": item["latitude"],
            "longitude": item["longitude"],
            "organizador": item["organizador"],
            "gratuito": item["gratuito"],
            "preco_minimo": item["preco_minimo"],
            "imagem_url": item["imagem_url"],
            "url_evento": item["url_evento"],
            "publicado": True,
            "hash_conteudo": "",
            "coletado_em": coletado_em,
            "origem_tipo": "recorrente",
            "verificado_em": coletado_em,
        }
        registro["hash_conteudo"] = _gerar_hash_conteudo(registro)
        eventos.append(registro)

    if limite and limite > 0:
        eventos = eventos[:limite]

    logger.info("Turismo Cívico gerou %d eventos oficiais em Brasília", len(eventos))
    return eventos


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
class MetricasTurismoCivico:
    """Métricas de observabilidade para solenidades cívicas e atrativos patrimoniais de Brasília."""

    executado_em: str = ""
    eventos_validos: int = 0
    total_coletados: int = 0
    total_duplicatas: int = 0
    total_gratuitos: int = 0
    total_solenidades_palacios: int = 0
    total_memoria_historica: int = 0
    tentativa_rede: bool = False
    sucesso_rede: bool = False
    usou_fallback: bool = False
    origem_tipo: str = "recorrente"
    idade_snapshot_dias: int = 0
    quantidade_descartados: int = 0
    quantidade_descartados_vencidos: int = 0
    duracao_segundos: float = 0.0
    distribuicao_ra: dict[str, int] = field(default_factory=dict)
    distribuicao_categoria: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def coletar_eventos_turismo_civico_com_metricas(
    permitir_fallback: bool = True,
    limite: int | None = None,
) -> tuple[list[dict[str, Any]], MetricasTurismoCivico]:
    """Gera eventos cívicos com rastreamento de métricas e telemetria."""
    inicio_perf = time.perf_counter()
    agora_iso = datetime.now().isoformat(timespec="seconds")
    metricas = MetricasTurismoCivico(executado_em=agora_iso)
    metricas.tentativa_rede = False
    metricas.sucesso_rede = False
    metricas.origem_tipo = "recorrente"
    metricas.usou_fallback = False

    eventos = coletar_eventos_turismo_civico(limite=limite)
    metricas.total_coletados = len(eventos)

    itens_validos: list[dict[str, Any]] = []
    vistos: set[str] = set()
    hoje_iso = agora_iso[:10]

    for ev in eventos:
        data_exp = ev.get("data_fim") or ev.get("data_inicio") or ""
        if data_exp and data_exp < hoje_iso:
            metricas.quantidade_descartados_vencidos += 1
            metricas.quantidade_descartados += 1
            continue

        id_ev = ev["id_evento"]
        if id_ev in vistos:
            metricas.total_duplicatas += 1
            metricas.quantidade_descartados += 1
            continue
        vistos.add(id_ev)

        if ev.get("gratuito"):
            metricas.total_gratuitos += 1
        cat = ev.get("categoria", "")
        if "Cívico" in cat or "Solenidades" in cat:
            metricas.total_solenidades_palacios += 1
        else:
            metricas.total_memoria_historica += 1

        itens_validos.append(ev)

    metricas.eventos_validos = len(itens_validos)
    metricas.duracao_segundos = round(time.perf_counter() - inicio_perf, 3)
    metricas.distribuicao_ra = dict(Counter(it.get("regiao_administrativa", "Plano Piloto") for it in itens_validos))
    metricas.distribuicao_categoria = dict(Counter(it.get("categoria", "Turismo Cívico & Solenidades") for it in itens_validos))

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


def salvar_csv_turismo_civico(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    if caminho is None:
        caminho = ROOT / "dados" / "scraper" / "eventos_turismo_civico.csv"
    import io

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=COLUNAS_EVENTOS, extrasaction="ignore")
    writer.writeheader()
    for ev in eventos:
        writer.writerow(ev)
    _escrever_atomico(caminho, output.getvalue())
    return caminho


def salvar_json_turismo_civico(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    if caminho is None:
        caminho = ROOT / "dados" / "scraper" / "eventos_turismo_civico.json"
    conteudo = json.dumps(eventos, ensure_ascii=False, indent=2)
    _escrever_atomico(caminho, conteudo)
    return caminho


def salvar_metricas_turismo_civico(metricas: MetricasTurismoCivico, caminho: Path | None = None) -> Path:
    if caminho is None:
        caminho = ROOT / "dados" / "scraper" / "eventos_turismo_civico_metricas.json"
    conteudo = json.dumps(metricas.to_dict(), ensure_ascii=False, indent=2)
    _escrever_atomico(caminho, conteudo)
    return caminho


def main() -> int:
    """Ponto de entrada de linha de comando."""
    parser = argparse.ArgumentParser(description="Coletor Turismo Cívico & Solenidades Brasília")
    parser.add_argument("--csv", default="dados/scraper/eventos_turismo_civico.csv", help="Caminho do CSV de saída")
    parser.add_argument("--json", default="dados/scraper/eventos_turismo_civico.json", help="Caminho do JSON de saída")
    parser.add_argument("--limite", type=int, default=None, help="Limite de eventos a gerar")
    args = parser.parse_args()

    eventos = coletar_eventos_turismo_civico(limite=args.limite)
    if not eventos:
        logger.warning("Nenhum evento cívico gerado.")
        return 1

    salvar_eventos_csv(eventos, args.csv)
    salvar_eventos_json(eventos, args.json)
    print(f"Sucesso: {len(eventos)} eventos de Turismo Cívico DF gerados.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
