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
    # --- Rede Porks (Porco & Chope) pelo DF ---
    {
        "slug": "porks-aguas-claras",
        "nome_evento": "Chope Artesanal, Porco e Rock no Porks Águas Claras",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "17:00",
        "hora_fim": "00:30",
        "local_nome": "Porks — Águas Claras",
        "endereco": "Avenida Pau Brasil, 10, Lojas 02, 03 e 04, Águas Claras",
        "bairro": "Águas Claras",
        "regiao_administrativa": "Águas Claras",
        "latitude": -15.8394,
        "longitude": -48.0235,
        "organizador": "Porks Brasília",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Pub descontraído em Águas Claras sem cobrança de couvert, com chopes artesanais e petiscos suínos.",
    },
    {
        "slug": "porks-asa-norte-402",
        "nome_evento": "Happy Hour e Chope Artesanal no Porks Asa Norte (402 Norte)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "17:00",
        "hora_fim": "00:30",
        "local_nome": "Porks — 402 Norte",
        "endereco": "CLN 402, Bloco A, Asa Norte",
        "bairro": "Asa Norte",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7798,
        "longitude": -47.8825,
        "organizador": "Porks Brasília",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Unidade da 402 Norte com torneiras de chope artesanal, torresmo e música ao vivo sem couvert.",
    },
    {
        "slug": "porks-asa-sul-103",
        "nome_evento": "Porco, Chope e Rock no Porks Asa Sul (103 Sul)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "17:00",
        "hora_fim": "00:30",
        "local_nome": "Porks — 103 Sul",
        "endereco": "CLS 103, Bloco B, Lojas 20 e 22, Asa Sul",
        "bairro": "Asa Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8092,
        "longitude": -47.8931,
        "organizador": "Porks Brasília",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Pub de rua na 103 Sul com chopes artesanais, petiscos acessíveis e clima descontraído.",
    },
    {
        "slug": "porks-sobradinho",
        "nome_evento": "Chope Artesanal e Petiscos no Porks Sobradinho",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "17:00",
        "hora_fim": "00:30",
        "local_nome": "Porks — Sobradinho",
        "endereco": "Quadra 01, CL 3, Loja 7, Sobradinho",
        "bairro": "Sobradinho",
        "regiao_administrativa": "Sobradinho",
        "latitude": -15.6542,
        "longitude": -47.7921,
        "organizador": "Porks Sobradinho",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Pub em Sobradinho com torneiras artesanais, petiscos suínos e música ao vivo sem taxa de serviço.",
    },
    {
        "slug": "porks-gama",
        "nome_evento": "Happy Hour e Chope Artesanal no Porks Gama",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "17:00",
        "hora_fim": "00:30",
        "local_nome": "Porks — Gama",
        "endereco": "Setor Central / Comercial do Gama",
        "bairro": "Setor Central",
        "regiao_administrativa": "Gama",
        "latitude": -16.0175,
        "longitude": -48.0642,
        "organizador": "Porks Gama",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Unidade do Porks no Gama com chope artesanal, porções acessíveis e ambiente animado.",
    },
    # --- Buteco do Toinzinho (Guará I) ---
    {
        "slug": "buteco-do-toinzinho-guara",
        "nome_evento": "Praça Aberta, Cerveja Gelada e Bingo no Buteco do Toinzinho (Guará I)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "12:00",
        "hora_fim": "00:00",
        "local_nome": "Buteco do Toinzinho — Guará I",
        "endereco": "Praça da QI 14, Guará I (próximo à Estação Metrô Guará)",
        "bairro": "Guará I",
        "regiao_administrativa": "Guará",
        "latitude": -15.8211,
        "longitude": -47.9778,
        "organizador": "Buteco do Toinzinho",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Clássico absoluto do Guará I com centenas de mesas ao ar livre na praça, garçons circulantes e bingo às quintas.",
    },
    # --- Rede Fausto & Manoel ---
    {
        "slug": "fausto-manoel-406-sul",
        "nome_evento": "Chope Zero Grau e Happy Hour no Fausto & Manoel (406 Sul)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "16:00",
        "hora_fim": "00:30",
        "local_nome": "Fausto & Manoel — 406 Sul",
        "endereco": "SCLS 406, Bloco A, Asa Sul",
        "bairro": "Asa Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8168,
        "longitude": -47.8998,
        "organizador": "Fausto & Manoel",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Tradicional bar e restaurante na Rua dos Restaurantes da Asa Sul, famoso pelo chope zero grau e petiscos.",
    },
    {
        "slug": "fausto-manoel-209-norte",
        "nome_evento": "Happy Hour e Petiscos no Fausto & Manoel (209 Norte)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "16:00",
        "hora_fim": "00:30",
        "local_nome": "Fausto & Manoel — 209 Norte",
        "endereco": "SCLN 209, Bloco A, Loja 15, Asa Norte",
        "bairro": "Asa Norte",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7582,
        "longitude": -47.8875,
        "organizador": "Fausto & Manoel",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Unidade da Asa Norte com dose dupla no happy hour, mix de pastéis e chope gelado.",
    },
    {
        "slug": "fausto-manoel-sudoeste",
        "nome_evento": "Encontro de Happy Hour no Fausto & Manoel (Sudoeste)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "16:00",
        "hora_fim": "00:30",
        "local_nome": "Fausto & Manoel — Sudoeste",
        "endereco": "CLSW 101, Bloco C, Sudoeste",
        "bairro": "Sudoeste",
        "regiao_administrativa": "Sudoeste/Octogonal",
        "latitude": -15.7988,
        "longitude": -47.9212,
        "organizador": "Fausto & Manoel",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Clássico ponto do Sudoeste com mesas externas, chope zero grau e petiscos fartos.",
    },
    {
        "slug": "fausto-manoel-aguas-claras",
        "nome_evento": "Chope Gelado e Petiscos no Fausto & Manoel (Águas Claras)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "16:00",
        "hora_fim": "00:30",
        "local_nome": "Fausto & Manoel — Águas Claras",
        "endereco": "Rua 36 Norte, Águas Claras",
        "bairro": "Águas Claras",
        "regiao_administrativa": "Águas Claras",
        "latitude": -15.8349,
        "longitude": -48.0311,
        "organizador": "Fausto & Manoel",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Unidade movimentada em Águas Claras para happy hour e reuniões de fim de semana.",
    },
    {
        "slug": "fausto-manoel-pontao-lago-sul",
        "nome_evento": "Pôr do Sol e Chope no Fausto & Manoel (Pontão do Lago Sul)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "12:00",
        "hora_fim": "23:00",
        "local_nome": "Fausto & Manoel — Pontão do Lago Sul",
        "endereco": "SHIS QI 10, Pontão do Lago Sul",
        "bairro": "Lago Sul",
        "regiao_administrativa": "Lago Sul",
        "latitude": -15.8262,
        "longitude": -47.8731,
        "organizador": "Fausto & Manoel",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
        "url_evento": "https://www.pontao.com.br/",
        "descricao": "Unidade à beira do Lago Paranoá no Pontão com vista panorâmica, petiscos e chope zero grau.",
    },
    # --- Mais Clássicos Plano Piloto, Sudoeste e Pontão ---
    {
        "slug": "versao-brasileira-204-sul",
        "nome_evento": "Samba, Pagode e Rota de Caipirinhas no Versão Brasileira (204 Sul)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "15:00",
        "hora_fim": "01:00",
        "local_nome": "Versão Brasileira Bar — 204 Sul",
        "endereco": "SHCS CLS 204, Bloco A, Loja 02, Asa Sul",
        "bairro": "Asa Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8091,
        "longitude": -47.8918,
        "organizador": "Versão Brasileira",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Boteco icônico da 204 Sul com samba, pagode, transmissão de jogos e carta de caipirinhas.",
    },
    {
        "slug": "bar-do-mendes-410-norte",
        "nome_evento": "Boteco Universitário Raiz no Bar do Mendes (410 Norte)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "17:00",
        "hora_fim": "01:00",
        "local_nome": "Bar do Mendes — 410 Norte",
        "endereco": "SCLN 410, Bloco C, Loja 60, Asa Norte",
        "bairro": "Asa Norte",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7558,
        "longitude": -47.8824,
        "organizador": "Mendes Bar",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Clássico ponto universitário da UnB na 410 Norte com preços populares e mesas na calçada.",
    },
    {
        "slug": "altas-gastrobar-206-norte",
        "nome_evento": "Coquetelaria Autoral e Jardim Suspenso no Altas Gastrobar (206 Norte)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "18:00",
        "hora_fim": "01:00",
        "local_nome": "Altas Gastrobar — 206 Norte",
        "endereco": "SCLN 206, Bloco C, Loja 7A, Asa Norte",
        "bairro": "Asa Norte",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7689,
        "longitude": -47.8861,
        "organizador": "Altas Gastrobar",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Gastrobar com pegada speakeasy, jardim suspenso e carta premiada de coquetéis na 206 Norte.",
    },
    {
        "slug": "tracado-bar-404-norte",
        "nome_evento": "Coquetelaria de Rua e Drinks Clássicos no Traçado Bar (404 Norte)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "18:00",
        "hora_fim": "01:00",
        "local_nome": "Traçado Bar — 404 Norte",
        "endereco": "SCLN 404, Bloco C, Asa Norte",
        "bairro": "Asa Norte",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7748,
        "longitude": -47.8825,
        "organizador": "Traçado Bar",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Bar informal de rua na 404 Norte focado em coquetelaria clássica e autoral.",
    },
    {
        "slug": "caju-limao-sudoeste",
        "nome_evento": "Happy Hour Diário e Petiscos no Caju Limão (Sudoeste)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "17:00",
        "hora_fim": "00:30",
        "local_nome": "Caju Limão — Sudoeste",
        "endereco": "CLSW 101 / Comércio Local do Sudoeste",
        "bairro": "Sudoeste",
        "regiao_administrativa": "Sudoeste/Octogonal",
        "latitude": -15.7982,
        "longitude": -47.9225,
        "organizador": "Caju Limão Bar",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Bar popular no Sudoeste conhecido pelo happy hour diário com chope e drinks variados.",
    },
    {
        "slug": "sallva-bar-pontao-lago-sul",
        "nome_evento": "Drinks e Gastronomia à Beira do Lago no Sallva Bar (Pontão)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "12:00",
        "hora_fim": "23:30",
        "local_nome": "Sallva Bar & Ristorante — Pontão",
        "endereco": "SHIS QI 10, Lote 1/30, Pontão do Lago Sul",
        "bairro": "Lago Sul",
        "regiao_administrativa": "Lago Sul",
        "latitude": -15.8264,
        "longitude": -47.8735,
        "organizador": "Sallva Bar",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
        "url_evento": "https://www.pontao.com.br/",
        "descricao": "Restaurante e bar contemporâneo no Pontão do Lago Sul com carta de drinks e vista para o Lago Paranoá.",
    },
    {
        "slug": "wine-garden-pontao-lago-sul",
        "nome_evento": "Vinhos e Pizzas ao Ar Livre no Wine Garden (Pontão do Lago Sul)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "16:00",
        "hora_fim": "23:00",
        "local_nome": "Wine Garden — Pontão do Lago Sul",
        "endereco": "SHIS QI 10, Lote 1/30, Jardins do Pontão, Lago Sul",
        "bairro": "Lago Sul",
        "regiao_administrativa": "Lago Sul",
        "latitude": -15.8259,
        "longitude": -47.8728,
        "organizador": "Wine Garden Brasília",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
        "url_evento": "https://www.pontao.com.br/",
        "descricao": "Espaço aberto nos jardins do Pontão focado em vinhos em taça, espumantes e pizzas artesanais.",
    },
    {
        "slug": "mormaii-surf-bar-pontao",
        "nome_evento": "Clima de Praia e Pôr do Sol no Mormaii Surf Bar (Pontão)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "12:00",
        "hora_fim": "23:00",
        "local_nome": "Mormaii Surf Bar — Pontão do Lago Sul",
        "endereco": "SHIS QI 10, Lote 1/30, Orla do Pontão, Lago Sul",
        "bairro": "Lago Sul",
        "regiao_administrativa": "Lago Sul",
        "latitude": -15.8266,
        "longitude": -47.8739,
        "organizador": "Mormaii Surf Bar",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.pontao.com.br/",
        "descricao": "Bar praiano à beira do Lago Paranoá com petiscos, drinks tropicais e música ao vivo.",
    },
    # --- Guará, Taguatinga, Ceilândia ---
    {
        "slug": "bar-do-galego-guara-2",
        "nome_evento": "Boteco Raiz e Porções Fartas no Bar do Galego (Guará II)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "12:00",
        "hora_fim": "23:30",
        "local_nome": "Bar do Galego — Guará II",
        "endereco": "QE 34, Guará II",
        "bairro": "Guará II",
        "regiao_administrativa": "Guará",
        "latitude": -15.8331,
        "longitude": -47.9754,
        "organizador": "Bar do Galego",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Boteco tradicional da QE 34 no Guará II com comida farta, cerveja de garrafa e clima familiar.",
    },
    {
        "slug": "olinda-bar-taguatinga",
        "nome_evento": "Culinária Nordestina e Chope Gelado no Olinda Bar (Taguatinga)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "12:00",
        "hora_fim": "00:00",
        "local_nome": "Olinda Bar e Restaurante — Taguatinga",
        "endereco": "CNB 2, Lote 2, Loja 1, Taguatinga Norte",
        "bairro": "Taguatinga Norte",
        "regiao_administrativa": "Taguatinga",
        "latitude": -15.8312,
        "longitude": -48.0558,
        "organizador": "Olinda Bar Taguatinga",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Tradicional bar e restaurante em Taguatinga com petiscos nordestinos fartos para grupos.",
    },
    {
        "slug": "bar-do-antenor-taguatinga-sul",
        "nome_evento": "Torresmo, Caldos e Espetinhos no Bar do Antenor (Taguatinga Sul)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "17:00",
        "hora_fim": "00:00",
        "local_nome": "Bar do Antenor — Taguatinga Sul",
        "endereco": "Setor D Sul, CSD 4, Lote 11, Loja 2, Taguatinga",
        "bairro": "Taguatinga Sul",
        "regiao_administrativa": "Taguatinga",
        "latitude": -15.8402,
        "longitude": -48.0541,
        "organizador": "Bar do Antenor",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Boteco raiz de Taguatinga Sul famoso pelo torresmo crocante, caldos quentes e espetinhos.",
    },
    {
        "slug": "legiao-rock-bar-taguatinga",
        "nome_evento": "Rock Nacional e Burgers Artesanais no Legião Rock Bar (Taguatinga)",
        "categoria": "Música e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "18:30",
        "hora_fim": "01:30",
        "local_nome": "Legião Rock Bar — Taguatinga Norte",
        "endereco": "CND 01, Lote 20, Loja 2, Taguatinga Norte",
        "bairro": "Taguatinga Norte",
        "regiao_administrativa": "Taguatinga",
        "latitude": -15.8285,
        "longitude": -48.0572,
        "organizador": "Legião Rock Bar",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Bar temático de rock em Taguatinga Norte em homenagem ao rock de Brasília, com burgers e cerveja.",
    },
    {
        "slug": "arena-adega-dos-amigos-ceilandia",
        "nome_evento": "Samba, Pagode e Petiscos na Arena Adega dos Amigos (Ceilândia)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "17:00",
        "hora_fim": "02:00",
        "local_nome": "Arena Adega dos Amigos — Ceilândia Sul",
        "endereco": "Setor N, EQNN 2/4, Bloco C, Loja 5, Ceilândia Sul",
        "bairro": "Ceilândia Sul",
        "regiao_administrativa": "Ceilândia",
        "latitude": -15.8262,
        "longitude": -48.1085,
        "organizador": "Arena Adega dos Amigos",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Bar e casa de eventos em Ceilândia Sul muito frequentado para rodas de samba e pagode.",
    },
    {
        "slug": "jotaka-cozinha-bar-ceilandia",
        "nome_evento": "Happy Hour e Petiscos no Jotaká Cozinha e Bar (Setor O)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "17:00",
        "hora_fim": "00:30",
        "local_nome": "Jotaká Cozinha e Bar — Ceilândia",
        "endereco": "Setor O, QNO 2, Loja 01, Ceilândia",
        "bairro": "Setor O",
        "regiao_administrativa": "Ceilândia",
        "latitude": -15.8021,
        "longitude": -48.1185,
        "organizador": "Jotaká Bar",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Gastrobar popular no Setor O em Ceilândia com drinks, petiscos e música.",
    },
    {
        "slug": "bar-do-luis-ceilandia-norte",
        "nome_evento": "Boteco Raiz e Cerveja Popular no Bar do Luis (Ceilândia Norte)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "15:00",
        "hora_fim": "23:30",
        "local_nome": "Bar do Luis — Ceilândia Norte",
        "endereco": "EQNM 34/36, Ceilândia Norte",
        "bairro": "Ceilândia Norte",
        "regiao_administrativa": "Ceilândia",
        "latitude": -15.8091,
        "longitude": -48.1052,
        "organizador": "Bar do Luis",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Boteco tradicional de bairro em Ceilândia Norte com porções simples e cerveja acessível.",
    },
    {
        "slug": "bar-do-chaguinha-ceilandia",
        "nome_evento": "Espetinhos e Jantinha Popular no Bar do Chaguinha (Ceilândia)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "17:00",
        "hora_fim": "23:30",
        "local_nome": "Bar do Chaguinha — Ceilândia Norte",
        "endereco": "QNM 22, Conjunto D, Lote 4, Ceilândia Norte",
        "bairro": "Ceilândia Norte",
        "regiao_administrativa": "Ceilândia",
        "latitude": -15.8124,
        "longitude": -48.1021,
        "organizador": "Bar do Chaguinha",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Ponto de encontro de bairro em Ceilândia famoso pelos espetinhos na brasa e jantinha.",
    },
    # --- Gama, Sobradinho, Planaltina, Vicente Pires ---
    {
        "slug": "trends-bar-gama-rock",
        "nome_evento": "Rock e Música ao Vivo no Trend's Bar (Gama)",
        "categoria": "Música e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "19:00",
        "hora_fim": "02:00",
        "local_nome": "Trend's Bar — Gama",
        "endereco": "Quadra 05, Lote 20, Setor Industrial do Gama",
        "bairro": "Setor Industrial",
        "regiao_administrativa": "Gama",
        "latitude": -16.0145,
        "longitude": -48.0558,
        "organizador": "Trend's Bar Gama",
        "gratuito": False,
        "preco_minimo": 15.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Principal ponto de rock e shows ao vivo do Gama no Setor Industrial.",
    },
    {
        "slug": "sarara-bar-petiscaria-gama",
        "nome_evento": "Boteco e Petiscaria Tradicional no Sarará Bar (Gama)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "17:00",
        "hora_fim": "00:30",
        "local_nome": "Sarará Bar e Petiscaria — Gama",
        "endereco": "Cine 01, Loja 01, Comercial Praça 1, Setor Leste, Gama",
        "bairro": "Setor Leste",
        "regiao_administrativa": "Gama",
        "latitude": -16.0192,
        "longitude": -48.0585,
        "organizador": "Sarará Bar",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Boteco popular no Setor Leste do Gama com petiscos tradicionais e cerveja gelada.",
    },
    {
        "slug": "dom-manju-bar-gama",
        "nome_evento": "Drinks e Música no Dom ManJu Bar (Centro Comercial Container, Gama)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "17:00",
        "hora_fim": "01:00",
        "local_nome": "Dom ManJu Restaurante Bar — Gama",
        "endereco": "Praça 01, Lote 13, Boxes 22-26, Setor Central, Gama",
        "bairro": "Setor Central",
        "regiao_administrativa": "Gama",
        "latitude": -16.0178,
        "longitude": -48.0647,
        "organizador": "Dom ManJu",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Bar e restaurante em espaço container no Setor Central do Gama.",
    },
    {
        "slug": "brasaria-sobradinho",
        "nome_evento": "Espetinhos, Jantinha e Chope na Brasaria (Sobradinho)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "17:30",
        "hora_fim": "00:00",
        "local_nome": "Brasaria — Sobradinho",
        "endereco": "Quadra 3, CL 02, Loja 6, Sobradinho I",
        "bairro": "Sobradinho",
        "regiao_administrativa": "Sobradinho",
        "latitude": -15.6512,
        "longitude": -47.7918,
        "organizador": "Brasaria Sobradinho",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Ponto popular em Sobradinho para espetinhos na brasa, jantinha e chope gelado.",
    },
    {
        "slug": "praero-bar-sobradinho",
        "nome_evento": "Happy Hour e Petiscos no Praêro Bar (Sobradinho)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "17:00",
        "hora_fim": "01:00",
        "local_nome": "Praêro Bar — Sobradinho",
        "endereco": "Quadra 15, Lojas 6 e 7, Sobradinho",
        "bairro": "Sobradinho",
        "regiao_administrativa": "Sobradinho",
        "latitude": -15.6472,
        "longitude": -47.7854,
        "organizador": "Praêro Bar",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Bar movimentado na Quadra 15 de Sobradinho para reunir amigos e petiscar.",
    },
    {
        "slug": "villa-rica-bar-sobradinho",
        "nome_evento": "Som ao Vivo e Cerveja Gelada no Villa Rica (Sobradinho)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "18:00",
        "hora_fim": "01:30",
        "local_nome": "Villa Rica Bar — Sobradinho",
        "endereco": "Quadra 15/17, CL 6, Sobradinho",
        "bairro": "Sobradinho",
        "regiao_administrativa": "Sobradinho",
        "latitude": -15.6465,
        "longitude": -47.7848,
        "organizador": "Villa Rica Sobradinho",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1511671782779-c97d3d27a1d4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Opção clássica de Sobradinho com música ao vivo e cerveja gelada.",
    },
    {
        "slug": "novo-bar-planaltina",
        "nome_evento": "Drinks e Noite Animada no Novo Bar Planaltina (Vila Buritis)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "18:00",
        "hora_fim": "01:30",
        "local_nome": "Novo Bar Planaltina",
        "endereco": "Quadra 02, Conjunto J, Lote 40, SRL (Buritis I), Planaltina",
        "bairro": "Vila Buritis",
        "regiao_administrativa": "Planaltina",
        "latitude": -15.6224,
        "longitude": -47.6542,
        "organizador": "Novo Bar Planaltina",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Espaço amplo na Vila Buritis em Planaltina com cardápio variado, drinks e música.",
    },
    {
        "slug": "alcatraz-pub-planaltina",
        "nome_evento": "Noite de Pub e Música no Alcatraz Pub (Planaltina)",
        "categoria": "Música e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "19:00",
        "hora_fim": "02:00",
        "local_nome": "Alcatraz Pub — Planaltina",
        "endereco": "Setor Tradicional, Quadra 61, Lote 15, Planaltina",
        "bairro": "Setor Tradicional",
        "regiao_administrativa": "Planaltina",
        "latitude": -15.6195,
        "longitude": -47.6518,
        "organizador": "Alcatraz Pub Planaltina",
        "gratuito": False,
        "preco_minimo": 15.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Pub tradicional do Setor Tradicional de Planaltina com público jovem e música ao vivo.",
    },
    {
        "slug": "quintal-restaurante-bar-vicente-pires",
        "nome_evento": "Área Aberta, Petiscos e Música ao Vivo no Quintal (Vicente Pires)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "16:00",
        "hora_fim": "01:00",
        "local_nome": "Quintal Restaurante e Bar — Vicente Pires",
        "endereco": "Rua 5, Chácara 101/1, Lote 01, Loja 01, Vicente Pires",
        "bairro": "Vicente Pires",
        "regiao_administrativa": "Vicente Pires",
        "latitude": -15.8042,
        "longitude": -48.0315,
        "organizador": "Quintal Vicente Pires",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Um dos bares mais procurados de Vicente Pires com área aberta, música ao vivo e petiscos variados.",
    },
    {
        "slug": "mavericks-choperia-vicente-pires",
        "nome_evento": "Chope Gelado e Porções na Choperia Mavericks (Vicente Pires)",
        "categoria": "Bares, Pubs e Vida Noturna",
        "dia_semana_alvo": 4,  # sexta-feira
        "hora_inicio": "17:00",
        "hora_fim": "00:30",
        "local_nome": "Bar e Choperia Mavericks — Vicente Pires",
        "endereco": "Rua 4A, Chácara 1A, Lote 1, Vicente Pires",
        "bairro": "Vicente Pires",
        "regiao_administrativa": "Vicente Pires",
        "latitude": -15.8061,
        "longitude": -48.0342,
        "organizador": "Mavericks Choperia",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1514933651103-005eec06c04b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": "Choperia na Rua 4A de Vicente Pires com happy hour movimentado e porções generosas.",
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

