"""Coletor de Bares, Botecos, Pubs, Casas de Música ao Vivo e Vida Noturna de Brasília.

Cobre os principais polos boêmios, rodas de samba/pagode, pubs de rock,
cervejarias artesanais e casas de música ao vivo em todo o Distrito Federal
(Asa Sul, Asa Norte, Setor Comercial Sul, Lago Sul, Sudoeste, Águas Claras,
Taguatinga, Guará, Samambaia e Ceilândia).

Compatível com o contrato canônico de 23 colunas (`COLUNAS_EVENTOS`) e `_common.py`.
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

from dados.scraper._common import (  # noqa: E402
    COLUNAS_EVENTOS,
    DIAS_SEMANA_PT,
    TZ_BRASILIA,
    calcular_proximo_dia_semana as _calcular_proximo_dia_semana,
    carregar_env,
    configurar_stdio_utf8,
    despublicar_eventos_vencidos_supabase,
    gerar_hash_conteudo as _gerar_hash_conteudo,
    salvar_csv_eventos,
    salvar_json_eventos,
    salvar_metricas_json,
    sincronizar_supabase_eventos,
)

carregar_env()
configurar_stdio_utf8()

logger = logging.getLogger("bsbora.scraper.bares_vida_noturna")

BARES_E_VIDA_NOTURNA_DF: list[dict[str, Any]] = [
    # --- Asa Sul ---
    {
        "slug": "boteco-boa-praca-asa-sul",
        "nome_evento": "Samba, Pagode e Happy Hour no Boteco Boa Praça (201 Sul)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "12:00",
        "hora_fim": "23:59",
        "local_nome": "Boteco Boa Praça — Asa Sul",
        "endereco": "CLS 201, Bloco A, Asa Sul",
        "bairro": "Asa Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8058,
        "longitude": -47.8891,
        "organizador": "Boteco Boa Praça Brasília",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Boteco animado na 201 Sul com mesinhas na calçada, petiscos clássicos, chope gelado e rodas de samba e pagode ao vivo.",
    },
    {
        "slug": "responsa-bar-asa-sul",
        "nome_evento": "Feijoada com Samba e Música ao Vivo no Responsa Bar",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "12:00",
        "hora_fim": "23:30",
        "local_nome": "Responsa Bar",
        "endereco": "CLS 202, Bloco B, Asa Sul",
        "bairro": "Asa Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8068,
        "longitude": -47.8902,
        "organizador": "Responsa Bar Brasília",
        "gratuito": False,
        "preco_minimo": 20.0,
        "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Gastrobar festivo na 202 Sul com feijoada aos fins de semana, drinks autorais e programação intensa de música ao vivo.",
    },
    {
        "slug": "uk-music-hall-rock-asa-sul",
        "nome_evento": "Noite de Rock e Pop Rock ao Vivo no UK Music Hall",
        "categoria": "Música e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "20:00",
        "hora_fim": "02:30",
        "local_nome": "UK Music Hall",
        "endereco": "CLS 411, Bloco B, Loja 28, Asa Sul",
        "bairro": "Asa Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8214,
        "longitude": -47.9052,
        "organizador": "UK Music Hall",
        "gratuito": False,
        "preco_minimo": 35.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Tradicional pub com temática londrina na Asa Sul, palco para bandas de rock e pop rock locais, pista e carta de drinks.",
    },
    {
        "slug": "bar-beirute-classico-109-sul",
        "nome_evento": "Encontro Boêmio Histórico e Kibe Clássico no Bar Beirute",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "17:00",
        "hora_fim": "01:00",
        "local_nome": "Bar Beirute — 109 Sul",
        "endereco": "CLS 109, Bloco A, Loja 2, Asa Sul",
        "bairro": "Asa Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8165,
        "longitude": -47.9046,
        "organizador": "Bar Beirute Brasília",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Ícone cultural e boêmio de Brasília desde 1966, ponto de encontro de gerações com kibe tradicional, cerveja gelada e mesas na calçada.",
    },
    # --- Asa Norte ---
    {
        "slug": "pinella-408-norte-musica-vinil",
        "nome_evento": "Noite de Jazz, MPB, Samba e Vinil no Bar Pinella",
        "categoria": "Música e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "18:00",
        "hora_fim": "01:30",
        "local_nome": "Pinella — 408 Norte",
        "endereco": "CLN 408, Bloco B, Loja 20, Asa Norte",
        "bairro": "Asa Norte",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7606,
        "longitude": -47.8824,
        "organizador": "Pinella Bar",
        "gratuito": False,
        "preco_minimo": 15.0,
        "imagem_url": "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Um dos bares mais queridos da Asa Norte, com curadoria musical de jazz, MPB, vinil e samba e área externa movimentada.",
    },
    {
        "slug": "bar-godofredo-408-norte",
        "nome_evento": "Happy Hour Universitário e Música no Bar Godofredo",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "18:00",
        "hora_fim": "02:00",
        "local_nome": "Bar Godofredo — 408 Norte",
        "endereco": "CLN 408, Bloco B, Loja 12, Asa Norte",
        "bairro": "Asa Norte",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7604,
        "longitude": -47.8826,
        "organizador": "Bar Godofredo",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Ponto clássico boêmio e universitário da 408 Norte, com pizzas artesanais, drinks e clima descontraído madrugada adentro.",
    },
    {
        "slug": "london-street-pub-214-norte",
        "nome_evento": "Cervejas Artesanais e Rock Britânico no London Street Pub",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "18:00",
        "hora_fim": "01:30",
        "local_nome": "London Street Pub",
        "endereco": "CLN 214, Bloco D, Asa Norte",
        "bairro": "Asa Norte",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7438,
        "longitude": -47.8886,
        "organizador": "London Street Pub",
        "gratuito": False,
        "preco_minimo": 20.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Pub de temática britânica na Asa Norte com chopes artesanais, carta de cervejas importadas, fish & chips e bandas ao vivo.",
    },
    {
        "slug": "oficina-bar-105-norte",
        "nome_evento": "Boteco Raiz, Cerveja Gelada e Som ao Vivo no Oficina Bar (105 Norte)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "17:00",
        "hora_fim": "01:00",
        "local_nome": "Oficina Bar — 105 Norte",
        "endereco": "CLN 105, Bloco C, Asa Norte",
        "bairro": "Asa Norte",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7745,
        "longitude": -47.8898,
        "organizador": "Oficina Bar DF",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Boteco descontraído com preços acessíveis, promoções de balde de cerveja, petiscos e música ao vivo.",
    },
    {
        "slug": "corina-cervejaria-galpao-sof-norte",
        "nome_evento": "Chope Artesanal Candango e Música no Galpão Corina Cervejaria",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "12:00",
        "hora_fim": "23:59",
        "local_nome": "Corina Cervejaria (Galpão Corina)",
        "endereco": "SOF Norte, Quadra 1, Conjunto B, Lote 11",
        "bairro": "Setor de Oficinas Norte",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7295,
        "longitude": -47.9022,
        "organizador": "Corina Cervejas Artesanais",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Fábrica e taproom da cervejaria artesanal candanga com torneiras frescas direto do tanque, food trucks e música ao vivo.",
    },
    # --- SCS / Orla Lago Sul ---
    {
        "slug": "criolina-scs-festa-brasilidades",
        "nome_evento": "Festa Criolina: Brasilidades, Black Music e Discotecagem no SCS",
        "categoria": "Música e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "20:00",
        "hora_fim": "03:00",
        "local_nome": "Espaço Criolina (SCS)",
        "endereco": "SCS Quadra 5, Bloco B — Centro Comercial Amazonas, Asa Sul",
        "bairro": "Setor Comercial Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7987,
        "longitude": -47.8891,
        "organizador": "Coletivo Criolina",
        "gratuito": False,
        "preco_minimo": 30.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Tradicional festa de Brasília dedicada à música brasileira, samba-rock, soul, rap e grooves com DJs e convidados.",
    },
    {
        "slug": "contexto-bar-beira-lago-samba",
        "nome_evento": "Roda de Samba e Pôr do Sol no Lago Paranoá — Contexto Bar",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "15:00",
        "hora_fim": "23:30",
        "local_nome": "Contexto Bar & Grill (Orla Lago Paranoá)",
        "endereco": "SCES Trecho 2, Conjunto 31, Setor de Clubes Esportivos Sul",
        "bairro": "Setor de Clubes Esportivos Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8224,
        "longitude": -47.8342,
        "organizador": "Contexto Bar",
        "gratuito": False,
        "preco_minimo": 30.0,
        "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Bar e espaço de convivência às margens do Lago Paranoá, famoso pelas tardes de domingo com samba, pagode e pôr do sol.",
    },
    # --- Águas Claras ---
    {
        "slug": "villa-carioca-aguas-claras",
        "nome_evento": "Choperia, Petiscos e Música ao Vivo no Villa Carioca",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "17:00",
        "hora_fim": "01:00",
        "local_nome": "Villa Carioca — Águas Claras",
        "endereco": "Rua 36 Norte / Quadra 301, Águas Claras",
        "bairro": "Águas Claras",
        "regiao_administrativa": "Águas Claras",
        "latitude": -15.8348,
        "longitude": -48.0315,
        "organizador": "Villa Carioca Bar",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Uma das choperias mais movimentadas de Águas Claras, com ambiente amplo, chope trincando, feijoada e música ao vivo.",
    },
    {
        "slug": "mr-hoppy-aguas-claras",
        "nome_evento": "Chope Artesanal e Burger no Mr. Hoppy Águas Claras",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "17:30",
        "hora_fim": "00:30",
        "local_nome": "Mr. Hoppy — Rua 7 Norte",
        "endereco": "Rua 7 Norte, Lote 3, Águas Claras",
        "bairro": "Águas Claras",
        "regiao_administrativa": "Águas Claras",
        "latitude": -15.8371,
        "longitude": -48.0252,
        "organizador": "Mr. Hoppy Beer & Burger",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Point jovem de Águas Claras com torneiras de chope artesanal a preços populares e smash burgers na brasa.",
    },
    {
        "slug": "london-music-bar-aguas-claras",
        "nome_evento": "Noite de Pop Rock ao Vivo no London Music Bar",
        "categoria": "Música e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "19:00",
        "hora_fim": "02:00",
        "local_nome": "London Music Bar — Águas Claras",
        "endereco": "Avenida Jacarandá, Lote 22, Águas Claras",
        "bairro": "Águas Claras",
        "regiao_administrativa": "Águas Claras",
        "latitude": -15.8385,
        "longitude": -48.0218,
        "organizador": "London Music Bar",
        "gratuito": False,
        "preco_minimo": 20.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Pub de música ao vivo na Avenida Jacarandá com repertório de pop rock nacional e internacional e coquetelaria.",
    },
    # --- Taguatinga ---
    {
        "slug": "caravellas-rock-bar-taguatinga",
        "nome_evento": "Clássicos do Rock e Rodízio Musical no Caravellas Rock Bar",
        "categoria": "Música e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "18:30",
        "hora_fim": "02:00",
        "local_nome": "Caravellas Rock Bar",
        "endereco": "CNB 3, Taguatinga Norte",
        "bairro": "Taguatinga Norte",
        "regiao_administrativa": "Taguatinga",
        "latitude": -15.8298,
        "longitude": -48.0559,
        "organizador": "Caravellas Rock Bar",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Reduto histórico do rock em Taguatinga Norte, famoso pelo rodízio de pedidos musicais das mesas e cerveja acessível.",
    },
    {
        "slug": "shot-rock-bar-samdu-taguatinga",
        "nome_evento": "Bandas de Rock ao Vivo no Shot Rock Bar (Samdu Norte)",
        "categoria": "Música e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "19:00",
        "hora_fim": "02:00",
        "local_nome": "Shot Rock Bar",
        "endereco": "QNA 30, Avenida Samdu Norte, Taguatinga Norte",
        "bairro": "Taguatinga Norte",
        "regiao_administrativa": "Taguatinga",
        "latitude": -15.8245,
        "longitude": -48.0605,
        "organizador": "Shot Rock Bar DF",
        "gratuito": False,
        "preco_minimo": 15.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Casa referência da cena rock de Taguatinga com bandas cover e autorais na Samdu Norte.",
    },
    # --- Guará ---
    {
        "slug": "lampiao-bar-bistro-guara",
        "nome_evento": "Sabores Nordestinos e Música ao Vivo no Lampião (Guará II)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "17:00",
        "hora_fim": "00:30",
        "local_nome": "Lampião Bar e Bistrô",
        "endereco": "QE 30, Conjunto M, Guará II",
        "bairro": "Guará II",
        "regiao_administrativa": "Guará",
        "latitude": -15.8304,
        "longitude": -47.9776,
        "organizador": "Lampião Guará",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Bar e bistrô temático nordestino muito querido no Guará II, com pratos premiados, cachaçaria e música ao vivo.",
    },
    {
        "slug": "savassi-bar-guara-1",
        "nome_evento": "Boteco Tradicional, Carne de Sol e Feijoada no Savassi (Guará I)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "11:30",
        "hora_fim": "23:30",
        "local_nome": "Savassi Bar e Restaurante",
        "endereco": "QI 2, Bloco A, Guará I",
        "bairro": "Guará I",
        "regiao_administrativa": "Guará",
        "latitude": -15.8152,
        "longitude": -47.9815,
        "organizador": "Savassi Guará",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Ponto tradicional do Guará I famoso pela feijoada de sábado, carne de sol na chapa e cerveja de garrafa bem gelada.",
    },
    # --- Samambaia ---
    {
        "slug": "toinha-rock-pub-samambaia",
        "nome_evento": "Shows de Rock e Tributos no Toinha Rock Pub (Samambaia)",
        "categoria": "Música e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "20:00",
        "hora_fim": "03:00",
        "local_nome": "Toinha Rock Pub",
        "endereco": "SOF Q. 9, Conjunto A, Lote 5, Samambaia / Taguatinga",
        "bairro": "Samambaia Norte",
        "regiao_administrativa": "Samambaia",
        "latitude": -15.8692,
        "longitude": -48.0751,
        "organizador": "Toinha Rock Pub",
        "gratuito": False,
        "preco_minimo": 30.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Uma das casas de show de rock e heavy metal mais estruturadas do DF, recebendo atrações nacionais e bandas da capital.",
    },
    {
        "slug": "refugio-cozinha-bar-samambaia",
        "nome_evento": "Noite de Karaokê, Drinks e Música no Refúgio Cozinha e Bar",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "18:00",
        "hora_fim": "01:30",
        "local_nome": "Refúgio Cozinha e Bar",
        "endereco": "QN 304, Conjunto 2, Samambaia Sul",
        "bairro": "Samambaia Sul",
        "regiao_administrativa": "Samambaia",
        "latitude": -15.8768,
        "longitude": -48.0894,
        "organizador": "Refúgio Bar Samambaia",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Bar acolhedor em Samambaia famoso pelas noites de karaokê aberto, drinks variados e ambiente de amigos.",
    },
    # --- Ceilândia ---
    {
        "slug": "tequila-bar-ceilandia-centro",
        "nome_evento": "Drinks, Petiscos e Noite Animada no Tequila Bar (Ceilândia)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "18:00",
        "hora_fim": "02:00",
        "local_nome": "Tequila Bar — Ceilândia",
        "endereco": "EQNM 2/4, Bloco A, Ceilândia Centro",
        "bairro": "Ceilândia Centro",
        "regiao_administrativa": "Ceilândia",
        "latitude": -15.8165,
        "longitude": -48.1072,
        "organizador": "Tequila Bar Ceilândia",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Ponto tradicional noturno no centro de Ceilândia com drinks, espetinhos, música e movimento intenso aos fins de semana.",
    },
    # --- Sudoeste ---
    {
        "slug": "oficina-bar-sudoeste-101",
        "nome_evento": "Happy Hour e Esportes no Telão no Oficina Bar (Sudoeste)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "16:00",
        "hora_fim": "01:00",
        "local_nome": "Oficina Bar — Sudoeste",
        "endereco": "CLSW 101, Bloco B, Sudoeste",
        "bairro": "Sudoeste",
        "regiao_administrativa": "Sudoeste/Octogonal",
        "latitude": -15.7985,
        "longitude": -47.9218,
        "organizador": "Oficina Bar DF",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Um dos botecos mais movimentados do Sudoeste para happy hour, transmissão de futebol e cerveja gelada.",
    },
    # --- Mais Polos Boêmios (SIG, Guará, Samambaia, SIA, Vila Planalto, Asa Norte) ---
    {
        "slug": "primeiro-bar-sig-happy-hour",
        "nome_evento": "Happy Hour, Música ao Vivo e Petiscos no Primeiro Bar (SIG)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "17:00",
        "hora_fim": "01:00",
        "local_nome": "Primeiro Bar — SIG",
        "endereco": "SIG Quadra 8, Lote 2375, Setor de Indústrias Gráficas",
        "bairro": "SIG",
        "regiao_administrativa": "Cruzeiro",
        "latitude": -15.7921,
        "longitude": -47.9212,
        "organizador": "Primeiro Bar Brasília",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Um dos points mais tradicionais de happy hour do SIG com samba, pagode, chope e petiscos variados.",
    },
    {
        "slug": "porks-guara-2-chope-porco",
        "nome_evento": "Chope Artesanal e Petiscos Suínos no Porks Guará II",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "17:00",
        "hora_fim": "00:30",
        "local_nome": "Porks — Guará II",
        "endereco": "QE 30, Conjunto I, Guará II",
        "bairro": "Guará II",
        "regiao_administrativa": "Guará",
        "latitude": -15.8308,
        "longitude": -47.9772,
        "organizador": "Porks Guará",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Bar descontraído no Guará II especializado em chope artesanal acessível e porções suínas.",
    },
    {
        "slug": "porks-samambaia-chope",
        "nome_evento": "Happy Hour e Chope Artesanal no Porks Samambaia",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "17:00",
        "hora_fim": "00:30",
        "local_nome": "Porks — Samambaia",
        "endereco": "QN 208, Conjunto A, Samambaia Norte",
        "bairro": "Samambaia Norte",
        "regiao_administrativa": "Samambaia",
        "latitude": -15.8705,
        "longitude": -48.0812,
        "organizador": "Porks Samambaia",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Ponto descontraído em Samambaia Norte com chope artesanal, hambúrgueres e música ao vivo.",
    },
    {
        "slug": "hop-capital-cervejaria-sia",
        "nome_evento": "Taproom Hop Capital Beer — Cervejas Artesanais e Food Trucks (SIA)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "14:00",
        "hora_fim": "23:30",
        "local_nome": "Hop Capital Beer — Taproom SIA",
        "endereco": "SIA Trecho 17, Rua 14, Lote 120",
        "bairro": "SIA",
        "regiao_administrativa": "SIA",
        "latitude": -15.8058,
        "longitude": -47.9625,
        "organizador": "Hop Capital Beer",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Cervejaria premiada de Brasília com taproom aberto ao público, torneiras artesanais e shows aos fins de semana.",
    },
    {
        "slug": "boteco-da-vila-planalto",
        "nome_evento": "Roda de Samba e Comida Candanga na Vila Planalto",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "12:00",
        "hora_fim": "22:00",
        "local_nome": "Polos Gastronômicos e Bares da Vila Planalto",
        "endereco": "Rua 1 / Acampamento Rabelo, Vila Planalto",
        "bairro": "Vila Planalto",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7928,
        "longitude": -47.8485,
        "organizador": "Polo Boêmio da Vila Planalto",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Histórico bairro pioneiro ao lado do Planalto, famoso pelos botecos de raiz, churrasco, feijoada e samba de domingo.",
    },
    {
        "slug": "mimo-bar-205-norte",
        "nome_evento": "Drinks Autorais, DJs e Jazz no Mimo Bar (205 Norte)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "18:00",
        "hora_fim": "01:30",
        "local_nome": "Mimo Bar — 205 Norte",
        "endereco": "CLN 205, Bloco C, Asa Norte",
        "bairro": "Asa Norte",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7742,
        "longitude": -47.8821,
        "organizador": "Mimo Bar Brasília",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Bar intimista na Asa Norte com coquetelaria autoral, iluminação acolhedora e sets de vinil e jazz.",
    },
]


@dataclass
class MetricasBares:
    """Métricas de observabilidade para bares, pubs e vida noturna de Brasília."""

    executado_em: str = ""
    eventos_validos: int = 0
    total_coletados: int = 0
    total_duplicatas: int = 0
    total_gratuitos: int = 0
    total_pagos: int = 0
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


def coletar_eventos_bares_vida_noturna(
    ref_date: datetime | None = None,
    limite: int | None = None,
) -> list[dict[str, Any]]:
    """Gera a programação semanal dos bares, pubs e casas noturnas do DF."""
    agora = ref_date or datetime.now(TZ_BRASILIA)
    coletado_em = agora.isoformat(timespec="seconds")

    eventos: list[dict[str, Any]] = []
    for item in BARES_E_VIDA_NOTURNA_DF:
        dt_alvo = _calcular_proximo_dia_semana(int(item.get("dia_semana_alvo", 5)), 0, ref_date=agora)
        data_iso = dt_alvo.strftime("%Y-%m-%d")
        dia_semana = DIAS_SEMANA_PT[dt_alvo.weekday()]

        registro: dict[str, Any] = {
            "id_evento": f"BAR-{item['slug']}",
            "fonte": "bares_vida_noturna",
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
            "latitude": float(item["latitude"]),
            "longitude": float(item["longitude"]),
            "organizador": item["organizador"],
            "gratuito": bool(item["gratuito"]),
            "preco_minimo": float(item["preco_minimo"]),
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

    logger.info("Bares & Vida Noturna gerou %d eventos no DF", len(eventos))
    return eventos


def coletar_eventos_bares_com_metricas(
    permitir_fallback: bool = True,
    limite: int | None = None,
) -> tuple[list[dict[str, Any]], MetricasBares]:
    """Coleta a programação de bares e vida noturna com telemetria completa."""
    inicio_perf = time.perf_counter()
    agora_iso = datetime.now(TZ_BRASILIA).isoformat(timespec="seconds")
    hoje_iso = agora_iso[:10]

    metricas = MetricasBares(executado_em=agora_iso)
    brutos = coletar_eventos_bares_vida_noturna(limite=limite)
    metricas.total_coletados = len(brutos)

    validos: list[dict[str, Any]] = []
    vistos: set[str] = set()
    for ev in brutos:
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
        else:
            metricas.total_pagos += 1
        validos.append(ev)

    metricas.eventos_validos = len(validos)
    metricas.duracao_segundos = round(time.perf_counter() - inicio_perf, 3)
    metricas.distribuicao_ra = dict(Counter(e.get("regiao_administrativa", "Plano Piloto") for e in validos))
    metricas.distribuicao_categoria = dict(Counter(e.get("categoria", "Bares, Pubs e Vida Noturna") for e in validos))

    return validos, metricas


def salvar_csv_bares(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_bares_brasilia.csv")
    return salvar_csv_eventos(eventos, destino)


def salvar_json_bares(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_bares_brasilia.json")
    return salvar_json_eventos(eventos, destino)


def salvar_metricas_bares(metricas: MetricasBares, caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_bares_brasilia_metricas.json")
    return salvar_metricas_json(metricas, destino)


def despublicar_bares_vencidos_supabase(
    hoje_iso: str | None = None,
    nome_tabela: str = "eventos_brasilia",
) -> int:
    """Marca eventos vencidos de bares como `publicado=false` no Supabase."""
    return despublicar_eventos_vencidos_supabase(
        nome_tabela=nome_tabela,
        hoje_iso=hoje_iso,
        fontes_escopo=("bares_vida_noturna",),
        log=logger,
    )


def sincronizar_supabase_bares(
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
        fontes_escopo=("bares_vida_noturna",),
        log=logger,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Coletor de Bares, Pubs e Vida Noturna de Brasília.")
    parser.add_argument("--sem-supabase", action="store_true", help="Não sincroniza com o Supabase.")
    parser.add_argument("--salvar-metricas", action="store_true", help="Grava arquivo de métricas.")
    parser.add_argument("--verbose", action="store_true", help="Log detalhado.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    eventos, metricas = coletar_eventos_bares_com_metricas()
    p_csv = salvar_csv_bares(eventos)
    p_json = salvar_json_bares(eventos)
    logger.info("Salvos %d eventos de bares e vida noturna em %s e %s", len(eventos), p_csv, p_json)

    if args.salvar_metricas:
        salvar_metricas_bares(metricas)

    if not args.sem_supabase:
        qtd = sincronizar_supabase_bares(eventos)
        logger.info("Sincronizados %d eventos de bares no Supabase.", qtd)

    return 0


if __name__ == "__main__":
    sys.exit(main())

