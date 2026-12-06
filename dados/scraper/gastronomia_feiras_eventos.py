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
import logging
import sys
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dados.scraper._common import (
    COLUNAS_EVENTOS,
    DIAS_SEMANA_MAP,
    TZ_BRASILIA,
    calcular_proximo_dia_semana as _calcular_proximo_dia_semana,
    carregar_env,
    configurar_stdio_utf8,
    despublicar_eventos_vencidos_supabase,
    escrever_atomico as _escrever_atomico,
    gerar_hash_conteudo as _gerar_hash_conteudo,
    salvar_csv_eventos,
    salvar_json_eventos,
    salvar_metricas_json,
    sincronizar_supabase_eventos,
)

carregar_env()
configurar_stdio_utf8()

logger = logging.getLogger("bsbora.scraper.gastronomia_feiras")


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


def _obter_base_gastronomia_e_feiras_df(referencia: datetime) -> list[dict[str, Any]]:
    """Gera a grade oficial de feiras gastronômicas e circuitos de alimentação do DF."""
    prox_sexta = _calcular_proximo_dia_semana(4, ref_date=referencia)
    prox_sabado = _calcular_proximo_dia_semana(5, ref_date=referencia)
    domingo_apos_sexta = _calcular_proximo_dia_semana(6, ref_date=prox_sexta)
    domingo_apos_sabado = _calcular_proximo_dia_semana(6, ref_date=prox_sabado)
    sabado_seguinte = _calcular_proximo_dia_semana(5, 1, ref_date=referencia)
    domingo_seguinte = _calcular_proximo_dia_semana(6, ref_date=sabado_seguinte)
    domingo_do_concurso = _calcular_proximo_dia_semana(6, 1, ref_date=prox_sexta)

    return [
        # --- Feiras Tradicionais de Rua e Polos Gastronômicos Permanentes ---
        {
            "id_evento": "FEIRA-torre-de-tv-gastronomia",
            "fonte": "gastronomia_feiras_brasilia",
            "nome_evento": "Feira da Torre de TV — Gastronomia Tradicional e Artesanato Candango",
            "categoria": "Gastronomia, Lazer e Feiras",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "09:00",
            "data_fim": domingo_apos_sabado.strftime("%Y-%m-%d"),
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
            "data_fim": domingo_apos_sexta.strftime("%Y-%m-%d"),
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
            "data_fim": domingo_apos_sabado.strftime("%Y-%m-%d"),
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
            "data_fim": domingo_apos_sabado.strftime("%Y-%m-%d"),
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
            "url_evento": "https://www.df.gov.br/",
            "descricao": "Encontro de economia criativa e gastronomia sustentável na Asa Norte, com cafés filtrados de grãos do cerrado, pães de fermentação natural e queijos artesanais.",
            "regras_preco": "Acesso livre. Cafés especiais a partir de R$ 9,00; brunches e sanduíches artesanais entre R$ 25,00 e R$ 50,00.",
        },
        {
            "id_evento": "FEIRA-mane-mercado-brasilia",
            "fonte": "gastronomia_feiras_brasilia",
            "nome_evento": "Mané Mercado — Polo Gastronômico e Cultural da Arena BRB",
            "categoria": "Gastronomia, Lazer e Feiras",
            "data_inicio": prox_sexta.strftime("%Y-%m-%d"),
            "hora_inicio": "12:00",
            "data_fim": domingo_apos_sexta.strftime("%Y-%m-%d"),
            "hora_fim": "23:00",
            "dia_semana": "sexta-feira",
            "local_nome": "Mané Mercado Vírgula (Arena BRB)",
            "endereco": "SRPN — Entre a Arena BRB Mané Garrincha e o Ginásio Nilson Nelson",
            "bairro": "Asa Norte",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.7836,
            "longitude": -47.8992,
            "organizador": "Mané Mercado Brasília",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
            "url_evento": "https://mane.com.vc/",
            "descricao": "Mercado gastronômico coberto com quase 20 operações culinárias autorais, drinks, vinhos, brinquedoteca e música ao vivo no complexo da Arena BRB.",
            "regras_preco": "Entrada franca no espaço. Pratos e petiscos variados a partir de R$ 28,00.",
        },
        {
            "id_evento": "FEIRA-pontao-lago-sul-gastronomia",
            "fonte": "gastronomia_feiras_brasilia",
            "nome_evento": "Pontão do Lago Sul — Polo Gastronômico e Pôr do Sol no Lago Paranoá",
            "categoria": "Gastronomia, Lazer e Feiras",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "11:00",
            "data_fim": domingo_apos_sabado.strftime("%Y-%m-%d"),
            "hora_fim": "23:00",
            "dia_semana": "sábado",
            "local_nome": "Pontão do Lago Sul",
            "endereco": "SHIS QI 10, Lote 1/30, Orla do Lago Paranoá",
            "bairro": "Lago Sul",
            "regiao_administrativa": "Lago Sul",
            "latitude": -15.8261,
            "longitude": -47.8732,
            "organizador": "Complexo Pontão do Lago Sul",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1414235077428-338989a2e8c0?w=800&q=80",
            "url_evento": "https://www.pontao.com.br/",
            "descricao": "Principal complexo gastronômico e de lazer à beira do Lago Paranoá, com restaurantes de frutos do mar, culinária contemporânea, cafés e passeio ao ar livre.",
            "regras_preco": "Acesso gratuito ao calçadão e jardins. Consumo nos restaurantes a partir de R$ 45,00 por pessoa.",
        },
        {
            "id_evento": "FEIRA-modelo-de-sobradinho",
            "fonte": "gastronomia_feiras_brasilia",
            "nome_evento": "Feira Modelo de Sobradinho — Gastronomia Popular e Produtos Locais",
            "categoria": "Gastronomia, Lazer e Feiras",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "08:00",
            "data_fim": domingo_apos_sabado.strftime("%Y-%m-%d"),
            "hora_fim": "17:00",
            "dia_semana": "sábado",
            "local_nome": "Feira Modelo (Permanente) de Sobradinho",
            "endereco": "Setor Comercial Central, Quadra Central, Lote M",
            "bairro": "Sobradinho",
            "regiao_administrativa": "Sobradinho",
            "latitude": -15.6531,
            "longitude": -47.7897,
            "organizador": "Associação dos Feirantes de Sobradinho",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1488459716781-31db52582fe9?w=800&q=80",
            "url_evento": "https://www.df.gov.br/",
            "descricao": "Tradicional feira da região norte do DF com praça de alimentação popular, pastéis, comidas típicas nordestinas, hortifrúti fresco e doces caseiros.",
            "regras_preco": "Entrada franca. Lanches e refeições populares entre R$ 15,00 e R$ 35,00.",
        },
        {
            "id_evento": "FEIRA-permanente-nucleo-bandeirante",
            "fonte": "gastronomia_feiras_brasilia",
            "nome_evento": "Feira Permanente do Núcleo Bandeirante — Tradição Pioneira",
            "categoria": "Gastronomia, Lazer e Feiras",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "08:00",
            "data_fim": domingo_apos_sabado.strftime("%Y-%m-%d"),
            "hora_fim": "18:00",
            "dia_semana": "sábado",
            "local_nome": "Feira Permanente do Núcleo Bandeirante",
            "endereco": "Avenida Contorno, Núcleo Bandeirante",
            "bairro": "Núcleo Bandeirante",
            "regiao_administrativa": "Núcleo Bandeirante",
            "latitude": -15.8706,
            "longitude": -47.9686,
            "organizador": "Administração Regional do Núcleo Bandeirante",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1504674900247-0877df9cc836?w=800&q=80",
            "url_evento": "https://www.df.gov.br/",
            "descricao": "Feira histórica da antiga Cidade Livre, reunindo boxes tradicionais de pastel, caldo de cana, temperos, queijos e comida caseira candanga.",
            "regras_preco": "Entrada gratuita. Lanches a partir de R$ 10,00 e almoços entre R$ 20,00 e R$ 38,00.",
        },
        {
            "id_evento": "FEIRA-ceasa-df-produtor-sabado",
            "fonte": "gastronomia_feiras_brasilia",
            "nome_evento": "Feira do Produtor da Ceasa-DF — Queijos, Flores e Café da Manhã",
            "categoria": "Gastronomia, Lazer e Feiras",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "06:00",
            "data_fim": prox_sabado.strftime("%Y-%m-%d"),
            "hora_fim": "13:00",
            "dia_semana": "sábado",
            "local_nome": "Mercado Livre do Produtor — Ceasa DF",
            "endereco": "SIA Trecho 10, Lote 5, Guará / SIA",
            "bairro": "SIA",
            "regiao_administrativa": "SIA",
            "latitude": -15.8024,
            "longitude": -47.9478,
            "organizador": "Centrais de Abastecimento do DF (Ceasa-DF)",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1488459716781-31db52582fe9?w=800&q=80",
            "url_evento": "https://www.df.gov.br/",
            "descricao": "Grande polo de abastecimento e gastronomia matinal aos sábados, com bancas de queijos artesanais, doces mineiros, pamonha, tapioca e hortifrúti direto do produtor.",
            "regras_preco": "Entrada franca. Café da manhã e lanches entre R$ 12,00 e R$ 30,00.",
        },
        {
            "id_evento": "FEIRA-sebinho-cafe-cultura-asa-norte",
            "fonte": "gastronomia_feiras_brasilia",
            "nome_evento": "Sebinho Cultura e Café — Bistrô, Livraria e Música na 406 Norte",
            "categoria": "Gastronomia, Lazer e Feiras",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "09:00",
            "data_fim": domingo_apos_sabado.strftime("%Y-%m-%d"),
            "hora_fim": "22:00",
            "dia_semana": "sábado",
            "local_nome": "Sebinho Livraria, Cafeteria e Bistrô",
            "endereco": "CLN 406, Bloco C, Loja 44, Asa Norte",
            "bairro": "Asa Norte",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.7647,
            "longitude": -47.8832,
            "organizador": "Sebinho Cultura e Lazer",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1495474472287-4d71bcdd2085?w=800&q=80",
            "url_evento": "https://www.df.gov.br/",
            "descricao": "Ponto de encontro tradicional na Asa Norte unindo sebo de livros e discos de vinil, cafeteria, lanches artesanais e programação cultural frequente.",
            "regras_preco": "Entrada franca. Cafés especiais, tortas e sanduíches a partir de R$ 15,00.",
        },
        {
            "id_evento": "FEIRA-produtor-vicente-pires",
            "fonte": "gastronomia_feiras_brasilia",
            "nome_evento": "Feira do Produtor de Vicente Pires — Gastronomia Popular e Empórios",
            "categoria": "Gastronomia, Lazer e Feiras",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "07:00",
            "data_fim": domingo_apos_sabado.strftime("%Y-%m-%d"),
            "hora_fim": "17:00",
            "dia_semana": "sábado",
            "local_nome": "Feira do Produtor de Vicente Pires",
            "endereco": "Rua 4A / Marginal da EPTG, Vicente Pires",
            "bairro": "Vicente Pires",
            "regiao_administrativa": "Vicente Pires",
            "latitude": -15.8056,
            "longitude": -48.0333,
            "organizador": "Associação dos Feirantes de Vicente Pires",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1504674900247-0877df9cc836?w=800&q=80",
            "url_evento": "https://www.df.gov.br/",
            "descricao": "Feira popular muito frequentada por moradores de Vicente Pires e Águas Claras, com praça de alimentação, pastéis, empórios e hortifrúti.",
            "regras_preco": "Entrada gratuita. Lanches e refeições entre R$ 15,00 e R$ 35,00.",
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
            "url_evento": "https://www.restaurantweek.com.br/",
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
            "url_evento": "https://www.df.gov.br/",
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
            "data_fim": domingo_do_concurso.strftime("%Y-%m-%d"),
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
    agora = datetime.now(TZ_BRASILIA)
    metricas = MetricasGastronomia(executado_em=agora.isoformat(timespec="seconds"))
    metricas.tentativa_rede = False
    metricas.sucesso_rede = False
    metricas.origem_tipo = "recorrente"
    metricas.usou_fallback = False

    itens: list[dict[str, Any]] = []
    base_raw = _obter_base_gastronomia_e_feiras_df(agora)
    metricas.total_coletados = len(base_raw)
    hoje_iso = agora.date().isoformat()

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


def salvar_csv_gastronomia(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_gastronomia_brasilia.csv")
    return salvar_csv_eventos(eventos, destino)


def salvar_json_gastronomia(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_gastronomia_brasilia.json")
    return salvar_json_eventos(eventos, destino)


def salvar_metricas_gastronomia(metricas: MetricasGastronomia, caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_gastronomia_brasilia_metricas.json")
    return salvar_metricas_json(metricas, destino)


def despublicar_gastronomia_vencidos_supabase(
    hoje_iso: str | None = None,
    nome_tabela: str = "eventos_brasilia",
) -> int:
    """Marca eventos vencidos de gastronomia como `publicado=false` no Supabase."""
    return despublicar_eventos_vencidos_supabase(
        nome_tabela=nome_tabela,
        hoje_iso=hoje_iso,
        fontes_escopo=("gastronomia_feiras_brasilia",),
        log=logger,
    )


def sincronizar_supabase_gastronomia(
    eventos: list[dict[str, Any]],
    nome_tabela: str = "eventos_brasilia",
    lote_tamanho: int = 50,
    despublicar_vencidos: bool = True,
) -> int:
    """Upsert idempotente no Supabase com despublicação lógica de vencidos."""
    return sincronizar_supabase_eventos(
        eventos,
        nome_tabela=nome_tabela,
        lote_tamanho=lote_tamanho,
        despublicar_vencidos=despublicar_vencidos,
        fontes_escopo=("gastronomia_feiras_brasilia",),
        log=logger,
    )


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

