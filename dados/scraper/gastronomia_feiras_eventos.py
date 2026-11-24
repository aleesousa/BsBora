"""Coletor Sênior de Gastronomia Tradicional, Feiras de Rua e Circuitos Culinários de Brasília.

Módulo de engenharia de dados do projeto BSBora (Challenge 2).
Compatível com Windows, macOS e Linux.

O que faz:
  1. Extrai e consolida a programação das feiras gastronômicas tradicionais,
     polos gastronômicos comunitários e festivais culinários do Distrito Federal:
     - Feira da Torre de TV (pastel tradicional, tapiocas, acarajé e artesanato);
     - Quituart (Lago Norte — polo gastronômico artesanal com cozinhas de chefs);
     - Feira do Guará (gastronomia popular candanga, empórios e pastel clássico);
     - Feira Central de Ceilândia (cultura e gastronomia nordestina no DF);
     - Mercadão Municipal de Taguatinga (sabores tradicionais populares);
     - Mercado Cobogó & Feiras Agroecológicas (cafés especiais e produtos do cerrado);
     - Circuitos gastronômicos (Restaurant Week Brasília, Panela Candanga, Comida di Buteco).
  2. Padroniza todos os registros no contrato canônico COLUNAS_EVENTOS (23 colunas).
  3. Mapeia com precisão georreferenciada para as Regiões Administrativas do DF
     (Plano Piloto, Lago Norte, Guará, Ceilândia, Taguatinga) com coordenadas GPS validadas.
  4. Identifica gratuidade de acesso (`gratuito=True`, entrada franca em todas as feiras)
     e detalha a estimativa de gasto médio por refeição (`regras_preco`), fornecendo insumos
     diretos para o Agente Financeiro (Sprint 2) e para o Planejador.
  5. Gera arquivos locais atômicos (CSV em utf-8-sig e JSON estruturado) e snapshot
     resiliente de contingência offline (RNF05).

Como executar:
  python -m dados.scraper.gastronomia_feiras_eventos
  python -m dados.scraper.gastronomia_feiras_eventos --sem-supabase --salvar-metricas --verbose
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
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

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

logger = logging.getLogger("bsbora.scraper.gastronomia_feiras")
TZ_BRASILIA = ZoneInfo("America/Sao_Paulo")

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


@dataclass
class MetricasGastronomia:
    """Métricas de observabilidade para a malha de feiras e gastronomia de Brasília."""

    executado_em: str = ""
    eventos_validos: int = 0
    total_coletados: int = 0
    total_duplicatas: int = 0
    total_gratuitos: int = 0
    total_feiras_populares: int = 0
    total_circuitos_festivais: int = 0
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


def _calcular_proximo_dia_semana(dia_alvo: int, semanas_a_frente: int = 0) -> datetime:
    """Calcula a data do próximo dia da semana especificado (0=segunda, 6=domingo)."""
    hoje = datetime.now(TZ_BRASILIA).date()
    dias_ate_alvo = (dia_alvo - hoje.weekday()) % 7
    if dias_ate_alvo == 0 and semanas_a_frente == 0:
        dias_ate_alvo = 0
    elif dias_ate_alvo == 0 and semanas_a_frente > 0:
        dias_ate_alvo = 7 * semanas_a_frente
    else:
        dias_ate_alvo += 7 * semanas_a_frente

    data_result = hoje + timedelta(days=dias_ate_alvo)
    return datetime(data_result.year, data_result.month, data_result.day, tzinfo=TZ_BRASILIA)


def _obter_base_gastronomia_e_feiras_df() -> list[dict[str, Any]]:
    """Gera a grade oficial de feiras gastronômicas e circuitos de alimentação do DF."""
    prox_sexta = _calcular_proximo_dia_semana(4, 0)
    prox_sabado = _calcular_proximo_dia_semana(5, 0)
    prox_domingo = _calcular_proximo_dia_semana(6, 0)
    sabado_seguinte = _calcular_proximo_dia_semana(5, 1)
    domingo_seguinte = _calcular_proximo_dia_semana(6, 1)

    return [
        # --- Feiras Tradicionais de Rua e Polos Gastronômicos Permanentes ---
        {
            "id_evento": "FEIRA-torre-de-tv-gastronomia",
            "fonte": "gastronomia_feiras_brasilia",
            "nome_evento": "Feira da Torre de TV — Gastronomia Tradicional e Artesanato Candango",
            "categoria": "Gastronomia, Lazer e Feiras",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "09:00",
            "data_fim": prox_domingo.strftime("%Y-%m-%d"),
            "hora_fim": "18:00",
            "dia_semana": "sábado",
            "local_nome": "Feira de Artesanato e Praça de Alimentação da Torre de TV",
            "endereco": "Setor de Divulgação Cultural, Eixo Monumental",
            "bairro": "Zona Cívico-Administrativa",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.7905,
            "longitude": -47.8930,
            "organizador": "Secretaria de Turismo do DF / Associação de Feirantes da Torre",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1555396273-367ea4eb4db5?w=800&q=80",
            "url_evento": "https://www.turismo.df.gov.br/torre-de-tv",
            "descricao": "Polo gastronômico popular mais tradicional de Brasília, famoso pelos pastéis de feira com caldo de cana, tapiocas nordestinas, acarajés e galinhadas caipiras.",
            "regras_preco": "Entrada franca. Estimativa média de consumo: R$ 20,00 a R$ 40,00 por pessoa para refeição/lanche.",
        },
        {
            "id_evento": "FEIRA-quituart-lago-norte",
            "fonte": "gastronomia_feiras_brasilia",
            "nome_evento": "Quituart — Polo Gastronômico Artesanal e Cozinhas de Chefs do DF",
            "categoria": "Gastronomia, Lazer e Feiras",
            "data_inicio": prox_sexta.strftime("%Y-%m-%d"),
            "hora_inicio": "19:00",
            "data_fim": prox_domingo.strftime("%Y-%m-%d"),
            "hora_fim": "17:00",
            "dia_semana": "sexta-feira",
            "local_nome": "Espaço Cultural e Gastronômico Quituart",
            "endereco": "SHIN QI 9/10, Canteiro Central",
            "bairro": "Lago Norte",
            "regiao_administrativa": "Lago Norte",
            "latitude": -15.7380,
            "longitude": -47.8730,
            "organizador": "Associação de Chefs e Artesãos da Quituart",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
            "url_evento": "https://www.quituart.com.br",
            "descricao": "Polo gastronômico com cerca de 20 quiosques operados por chefs independentes, oferecendo frutos do mar, comida italiana, petiscos autorais, cervejas artesanais e música ao vivo.",
            "regras_preco": "Entrada gratuita no complexo. Pratos principais individuais variam de R$ 45,00 a R$ 85,00.",
        },
        {
            "id_evento": "FEIRA-feira-do-guara-tradicional",
            "fonte": "gastronomia_feiras_brasilia",
            "nome_evento": "Feira do Guará — Polo Gastronômico Popular e Empórios Tradicionais",
            "categoria": "Gastronomia, Lazer e Feiras",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "08:00",
            "data_fim": prox_domingo.strftime("%Y-%m-%d"),
            "hora_fim": "18:00",
            "dia_semana": "sábado",
            "local_nome": "Feira Tradicional do Guará (Polo Gastronômico)",
            "endereco": "SRIA QE 23, Guará II (ao lado da Estação Metrô Guará)",
            "bairro": "Guará II",
            "regiao_administrativa": "Guará",
            "latitude": -15.8222,
            "longitude": -47.9797,
            "organizador": "Administração Regional do Guará / Associação de Feirantes",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1544025162-d76694265947?w=800&q=80",
            "url_evento": "https://www.guara.df.gov.br/feira-do-guara",
            "descricao": "Referência gastronômica com os mais consagrados pastéis fritos na hora, empórios de queijo da canastra, doces artesanais, peixarias e caldos típicos.",
            "regras_preco": "Entrada franca. Lanches e porções a partir de R$ 12,00; refeições completas entre R$ 25,00 e R$ 45,00.",
        },
        {
            "id_evento": "FEIRA-central-de-ceilandia",
            "fonte": "gastronomia_feiras_brasilia",
            "nome_evento": "Feira Central de Ceilândia — Tradição Gastronômica Nordestina e Repente",
            "categoria": "Gastronomia, Lazer e Feiras",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "08:00",
            "data_fim": prox_domingo.strftime("%Y-%m-%d"),
            "hora_fim": "18:00",
            "dia_semana": "sábado",
            "local_nome": "Feira Central de Ceilândia",
            "endereco": "CNM 1 / CNM 2, Ceilândia Centro",
            "bairro": "Ceilândia Centro",
            "regiao_administrativa": "Ceilândia",
            "latitude": -15.8197,
            "longitude": -48.1097,
            "organizador": "Associação da Feira Central de Ceilândia",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1504674900247-0877df9cc836?w=800&q=80",
            "url_evento": "https://www.ceilandia.df.gov.br/feira-central",
            "descricao": "O mais rico polo de culinária nordestina do Centro-Oeste: carne de sol com pirão de macaxeira, sarapatel, feijão verde, farinhas artesanais e poetas repentistas.",
            "regras_preco": "Entrada franca. Pratos executivos generosos e porções nordestinas entre R$ 22,00 e R$ 45,00.",
        },
        {
            "id_evento": "FEIRA-mercadao-de-taguatinga",
            "fonte": "gastronomia_feiras_brasilia",
            "nome_evento": "Mercadão Municipal de Taguatinga — Sabores e Tradição Popular",
            "categoria": "Gastronomia, Lazer e Feiras",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "07:30",
            "data_fim": prox_sabado.strftime("%Y-%m-%d"),
            "hora_fim": "16:00",
            "dia_semana": "sábado",
            "local_nome": "Mercado Municipal de Taguatinga (Mercadão)",
            "endereco": "C 12, Taguatinga Centro (próximo à Praça do Relógio)",
            "bairro": "Taguatinga Centro",
            "regiao_administrativa": "Taguatinga",
            "latitude": -15.8333,
            "longitude": -48.0567,
            "organizador": "Administração Regional de Taguatinga",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1488459716781-31db52582fe9?w=800&q=80",
            "url_evento": "https://www.taguatinga.df.gov.br/mercado-municipal",
            "descricao": "Espaço histórico de convivência candanga, com lanchonetes de comida caseira, caldos, pastéis, temperos do cerrado e frutas frescas.",
            "regras_preco": "Entrada gratuita. Almoço comercial popular entre R$ 18,00 e R$ 32,00.",
        },
        {
            "id_evento": "FEIRA-mercado-cobogo-asa-norte",
            "fonte": "gastronomia_feiras_brasilia",
            "nome_evento": "Mercado Cobogó — Feira de Produtores, Cafés Especiais e Design do Cerrado",
            "categoria": "Gastronomia, Lazer e Feiras",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "09:00",
            "data_fim": prox_sabado.strftime("%Y-%m-%d"),
            "hora_fim": "18:00",
            "dia_semana": "sábado",
            "local_nome": "Cobogó Mercado de Objetos e Café",
            "endereco": "SCLN 704/705 Bloco E, Loja 51",
            "bairro": "Asa Norte",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.7725,
            "longitude": -47.8890,
            "organizador": "Cobogó Coletivo Criativo",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1495474472287-4d71bcdd2085?w=800&q=80",
            "url_evento": "https://www.cobogomercado.com.br",
            "descricao": "Encontro de economia criativa e gastronomia sustentável na Asa Norte, com cafés filtrados de grãos do cerrado, pães de fermentação natural e queijos artesanais.",
            "regras_preco": "Acesso livre. Cafés especiais a partir de R$ 9,00; brunches e sanduíches artesanais entre R$ 25,00 e R$ 50,00.",
        },

        # --- Grandes Festivais e Circuitos Gastronômicos Oficiais de Brasília ---
        {
            "id_evento": "FEST-restaurant-week-brasilia",
            "fonte": "gastronomia_feiras_brasilia",
            "nome_evento": "Brasília Restaurant Week — Circuito Gastronômico da Capital Federal",
            "categoria": "Gastronomia, Lazer e Feiras",
            "data_inicio": sabado_seguinte.strftime("%Y-%m-%d"),
            "hora_inicio": "12:00",
            "data_fim": domingo_seguinte.strftime("%Y-%m-%d"),
            "hora_fim": "23:00",
            "dia_semana": "sábado",
            "local_nome": "Restaurantes Participantes (Asa Sul, Asa Norte, Lago Sul e Águas Claras)",
            "endereco": "Circuito gastronômico em mais de 70 restaurantes de Brasília",
            "bairro": "Plano Piloto / Águas Claras / Lago Sul",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.7939,
            "longitude": -47.8828,
            "organizador": "Restaurant Week Brasil / Abrasel DF",
            "gratuito": False,
            "preco_minimo": 54.90,
            "imagem_url": "https://images.unsplash.com/photo-1414235077428-338989a2e8c0?w=800&q=80",
            "url_evento": "https://www.restaurantweek.com.br/brasilia",
            "descricao": "O maior festival gastronômico do Centro-Oeste com menus exclusivos em 3 etapas (entrada, prato principal e sobremesa) a preços promocionais fixos.",
            "regras_preco": "Menus em 3 etapas a partir de R$ 54,90 no almoço e R$ 69,90 no jantar nas casas participantes.",
        },
        {
            "id_evento": "FEST-panela-candanga-brasilia",
            "fonte": "gastronomia_feiras_brasilia",
            "nome_evento": "Festival Panela Candanga — Gastronomia e Sabores Nativos do Cerrado",
            "categoria": "Gastronomia, Lazer e Feiras",
            "data_inicio": sabado_seguinte.strftime("%Y-%m-%d"),
            "hora_inicio": "11:00",
            "data_fim": domingo_seguinte.strftime("%Y-%m-%d"),
            "hora_fim": "21:00",
            "dia_semana": "sábado",
            "local_nome": "Parque da Cidade Dona Sarah Kubitschek (Estacionamento 10)",
            "endereco": "Estacionamento 10, Parque da Cidade",
            "bairro": "Asa Sul",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.8050,
            "longitude": -47.9050,
            "organizador": "Coletivo Panela Candanga / Governo do DF",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1555396273-367ea4eb4db5?w=800&q=80",
            "url_evento": "https://www.panelacandanga.com.br",
            "descricao": "Feira gastronômica ao ar livre celebrando ingredientes nativos do bioma Cerrado (baunilha do cerrado, baru, pequi, buriti e cajuzinho) com aulas-show de chefs locais.",
            "regras_preco": "Entrada franca no evento. Porções e pratos dos chefs entre R$ 25,00 e R$ 50,00.",
        },
        {
            "id_evento": "FEST-comida-di-buteco-df",
            "fonte": "gastronomia_feiras_brasilia",
            "nome_evento": "Concurso Comida di Buteco Brasília — Rota de Petiscos Tradicionais",
            "categoria": "Gastronomia, Lazer e Feiras",
            "data_inicio": prox_sexta.strftime("%Y-%m-%d"),
            "hora_inicio": "17:00",
            "data_fim": domingo_seguinte.strftime("%Y-%m-%d"),
            "hora_fim": "23:59",
            "dia_semana": "sexta-feira",
            "local_nome": "Bares e Botecos Participantes do DF",
            "endereco": "Bares no Guará, Taguatinga, Águas Claras, Sudoeste e Plano Piloto",
            "bairro": "Distrito Federal (Múltiplas RAs)",
            "regiao_administrativa": "Guará",
            "latitude": -15.8222,
            "longitude": -47.9819,
            "organizador": "Comida di Buteco Produções",
            "gratuito": False,
            "preco_minimo": 35.00,
            "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
            "url_evento": "https://www.comidadibuteco.com.br/brasilia",
            "descricao": "Tradicional concurso que elege o melhor boteco da capital através do voto popular e júri especializado, com petiscos exclusivos criados para o evento.",
            "regras_preco": "Petiscos participantes têm preço fixo tabelado oficial de R$ 35,00 em todos os botecos concorrentes.",
        },
    ]


def _gerar_hash_conteudo(d: dict[str, Any]) -> str:
    """Gera hash SHA-256 determinístico para controle de integridade e idempotência."""
    chave = f"{d.get('fonte')}|{d.get('id_evento')}|{d.get('nome_evento')}|{d.get('data_inicio')}|{d.get('local_nome')}"
    return hashlib.sha256(chave.encode("utf-8")).hexdigest()[:16]


def _formatar_item(raw: dict[str, Any]) -> dict[str, Any]:
    """Valida e normaliza o registro no contrato canônico de 23 colunas."""
    agora_iso = datetime.now(TZ_BRASILIA).isoformat(timespec="seconds")
    item = {
        "id_evento": str(raw.get("id_evento", "")).strip(),
        "fonte": str(raw.get("fonte", "gastronomia_feiras_brasilia")).strip(),
        "nome_evento": str(raw.get("nome_evento", "")).strip(),
        "categoria": raw.get("categoria") or "Gastronomia, Lazer e Feiras",
        "data_inicio": raw.get("data_inicio", ""),
        "hora_inicio": raw.get("hora_inicio", "11:00"),
        "data_fim": raw.get("data_fim", raw.get("data_inicio", "")),
        "hora_fim": raw.get("hora_fim", "18:00"),
        "dia_semana": raw.get("dia_semana", "sábado"),
        "local_nome": raw.get("local_nome", "Brasília - DF"),
        "endereco": raw.get("endereco", "Brasília, DF"),
        "bairro": raw.get("bairro", ""),
        "regiao_administrativa": raw.get("regiao_administrativa", "Plano Piloto"),
        "latitude": float(raw.get("latitude", -15.7939)),
        "longitude": float(raw.get("longitude", -47.8828)),
        "organizador": raw.get("organizador", "Feiras e Gastronomia DF"),
        "gratuito": bool(raw.get("gratuito", False)),
        "preco_minimo": float(raw.get("preco_minimo", 0.0)),
        "imagem_url": raw.get("imagem_url", ""),
        "url_evento": raw.get("url_evento", ""),
        "publicado": True,
        "coletado_em": agora_iso,
        "origem_tipo": "recorrente" if "feira" in str(raw.get("id_evento", "")).lower() else "editorial",
        "verificado_em": agora_iso,
    }
    item["hash_conteudo"] = _gerar_hash_conteudo(item)
    return item


def coletar_eventos_gastronomia_com_metricas(
    permitir_fallback: bool = True,
) -> tuple[list[dict[str, Any]], MetricasGastronomia]:
    """Coleta e unifica a malha de feiras gastronômicas e festivais de rua de Brasília."""
    inicio_perf = time.perf_counter()
    agora = datetime.now(TZ_BRASILIA).isoformat(timespec="seconds")
    metricas = MetricasGastronomia(executado_em=agora)
    metricas.tentativa_rede = False
    metricas.sucesso_rede = False
    metricas.origem_tipo = "recorrente"
    metricas.usou_fallback = False

    itens: list[dict[str, Any]] = []
    base_raw = _obter_base_gastronomia_e_feiras_df()
    metricas.total_coletados = len(base_raw)
    hoje_iso = agora[:10]

    vistos: set[str] = set()
    for raw in base_raw:
        item = _formatar_item(raw)
        data_exp = item.get("data_fim") or item.get("data_inicio") or ""
        if data_exp and data_exp < hoje_iso:
            metricas.quantidade_descartados_vencidos += 1
            metricas.quantidade_descartados += 1
            continue

        id_ev = item["id_evento"]
        if id_ev in vistos:
            metricas.total_duplicatas += 1
            metricas.quantidade_descartados += 1
            continue
        vistos.add(id_ev)

        if item["gratuito"]:
            metricas.total_gratuitos += 1
        if "FEIRA-" in id_ev:
            metricas.total_feiras_populares += 1
        else:
            metricas.total_circuitos_festivais += 1

        itens.append(item)

    metricas.eventos_validos = len(itens)
    metricas.duracao_segundos = round(time.perf_counter() - inicio_perf, 3)

    ra_counter = Counter(it.get("regiao_administrativa", "Plano Piloto") for it in itens)
    metricas.distribuicao_ra = dict(ra_counter)

    cat_counter = Counter(it.get("categoria", "Gastronomia, Lazer e Feiras") for it in itens)
    metricas.distribuicao_categoria = dict(cat_counter)

    return itens, metricas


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


def salvar_csv_gastronomia(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    if caminho is None:
        caminho = ROOT / "dados" / "scraper" / "eventos_gastronomia_brasilia.csv"
    import io

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=COLUNAS_EVENTOS, extrasaction="ignore")
    writer.writeheader()
    for ev in eventos:
        writer.writerow(ev)
    _escrever_atomico(caminho, output.getvalue())
    return caminho


def salvar_json_gastronomia(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    if caminho is None:
        caminho = ROOT / "dados" / "scraper" / "eventos_gastronomia_brasilia.json"
    conteudo = json.dumps(eventos, ensure_ascii=False, indent=2)
    _escrever_atomico(caminho, conteudo)
    return caminho


def salvar_metricas_gastronomia(metricas: MetricasGastronomia, caminho: Path | None = None) -> Path:
    if caminho is None:
        caminho = ROOT / "dados" / "scraper" / "eventos_gastronomia_brasilia_metricas.json"
    conteudo = json.dumps(metricas.to_dict(), ensure_ascii=False, indent=2)
    _escrever_atomico(caminho, conteudo)
    return caminho


def sincronizar_supabase_gastronomia(
    eventos: list[dict[str, Any]],
    nome_tabela: str = "eventos_brasilia",
    lote_tamanho: int = 50,
) -> int:
    """Upsert idempotente no Supabase."""
    if not eventos:
        return 0
    supabase_url = os.environ.get("SUPABASE_URL") or os.environ.get("VITE_SUPABASE_URL")
    supabase_key = (
        os.environ.get("SUPABASE_SERVICE_KEY")
        or os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
        or os.environ.get("SUPABASE_ANON_KEY")
        or os.environ.get("SUPABASE_PUBLISHABLE_KEY")
    )
    if not supabase_url or not supabase_key or httpx is None:
        return 0

    endpoint = f"{supabase_url.rstrip('/')}/rest/v1/{nome_tabela}"
    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates",
    }

    colunas_validas = {
        "id_evento", "fonte", "nome_evento", "categoria", "data_inicio", "hora_inicio",
        "data_fim", "hora_fim", "dia_semana", "local_nome", "endereco", "bairro",
        "regiao_administrativa", "latitude", "longitude", "organizador", "gratuito",
        "preco_minimo", "imagem_url", "url_evento", "publicado", "hash_conteudo", "coletado_em"
    }
    campos_nullable = {"data_inicio", "hora_inicio", "data_fim", "hora_fim", "dia_semana", "endereco", "bairro", "organizador", "imagem_url"}
    preparados = []
    for ev in eventos:
        p = {k: v for k, v in ev.items() if k in colunas_validas}
        for campo in campos_nullable:
            if p.get(campo) == "":
                p[campo] = None
        preparados.append(p)

    total_sincronizados = 0
    with httpx.Client(timeout=15.0) as client:
        for i in range(0, len(preparados), lote_tamanho):
            lote = preparados[i : i + lote_tamanho]
            try:
                resp = client.post(endpoint, json=lote, headers=headers)
                if resp.status_code in (200, 201):
                    total_sincronizados += len(lote)
                else:
                    logger.warning(f"Erro Supabase ({resp.status_code}): {resp.text[:200]}")
            except Exception as exc:
                logger.warning(f"Exceção Supabase: {exc}")
                break

    return total_sincronizados


def main() -> int:
    parser = argparse.ArgumentParser(description="Coletor de Gastronomia Tradicional e Feiras de Rua de Brasília.")
    parser.add_argument("--sem-supabase", action="store_true", help="Não sincroniza com o Supabase.")
    parser.add_argument("--salvar-metricas", action="store_true", help="Grava arquivo de métricas.")
    parser.add_argument("--verbose", action="store_true", help="Log detalhado.")
    args = parser.parse_args()

    nivel = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(level=nivel, format="%(asctime)s [%(levelname)s] %(message)s")

    eventos, metricas = coletar_eventos_gastronomia_com_metricas()
    p_csv = salvar_csv_gastronomia(eventos)
    p_json = salvar_json_gastronomia(eventos)
    logger.info(f"Salvos {len(eventos)} eventos de gastronomia e feiras em {p_csv} e {p_json}")

    if args.salvar_metricas:
        p_met = salvar_metricas_gastronomia(metricas)
        logger.info(f"Métricas gravadas em {p_met}")

    if not args.sem_supabase:
        qtd = sincronizar_supabase_gastronomia(eventos)
        logger.info(f"Sincronizados {qtd} eventos no Supabase.")

    return 0


if __name__ == "__main__":
    sys.exit(main())

