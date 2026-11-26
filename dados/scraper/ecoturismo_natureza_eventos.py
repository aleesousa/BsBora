"""Coletor e gerador de eventos e atrativos de Ecoturismo, Cachoeiras e Natureza Ativa no DF.

Este módulo cataloga e projeta expedições de ecoturismo, circuitos de cachoeiras,
trilhas na mata, unidades de conservação e parques ecológicos do Distrito Federal
(Poço Azul, Chapada Imperial, Salto do Tororó, FLONA, Olhos D'Água, Ermida e Parque das Garças).

Compatível com o contrato unificado de 23 colunas (COLUNAS_EVENTOS) e RNF05.
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import sys
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from dados.scraper._common import (
    COLUNAS_EVENTOS,
    DIAS_SEMANA_PT,
    ROOT,
    TZ_BRASILIA,
    carregar_env,
    configurar_stdio_utf8,
    despublicar_eventos_vencidos_supabase,
    escrever_atomico as _escrever_atomico,
    salvar_csv_eventos,
    salvar_json_eventos,
    salvar_metricas_json,
    sincronizar_supabase_eventos,
)

carregar_env()
configurar_stdio_utf8()

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("bsbora.scraper.ecoturismo_natureza")

ATRATIVOS_ECOTURISMO: list[dict[str, Any]] = [
    {
        "slug": "poco-azul-circuito-cachoeiras",
        "nome_evento": "Expedição Ecológica às Cachoeiras do Poço Azul e Cascata da Gruta",
        "categoria": "Ecoturismo & Cachoeiras",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "08:30",
        "hora_fim": "16:30",
        "local_nome": "Complexo Turístico Poço Azul",
        "endereco": "DF-540 / Chapada da Vendinha, Brazlândia",
        "bairro": "Área Rural de Brazlândia",
        "regiao_administrativa": "Brazlândia",
        "latitude": -15.5450,
        "longitude": -48.2480,
        "organizador": "Ecoturismo Poço Azul DF",
        "gratuito": False,
        "preco_minimo": 25.0,
        "imagem_url": "https://images.unsplash.com/photo-1432405972618-c60b0225b8f9?w=800&q=80",
        "url_evento": "https://turismo.df.gov.br/poco-azul/",
        "descricao": (
            "Trilha ecológica pelo cânion de rochas calcárias esculpidas pelas águas cristalinas do Rio Maranhão. "
            "Banho nas piscinas naturais do Poço Azul, Cascata da Gruta e Poço da Lapa, "
            "com vegetação densa de mata de galeria e rica fauna do Cerrado."
        ),
    },
    {
        "slug": "chapada-imperial-circuito-trilhas",
        "nome_evento": "Circuito de Trilhas Ecológicas e Cachoeiras na Chapada Imperial",
        "categoria": "Ecoturismo & Aventura",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "09:00",
        "hora_fim": "17:30",
        "local_nome": "Santuário Ecológico Chapada Imperial",
        "endereco": "Rodovia DF-001 / DF-220, Brazlândia",
        "bairro": "Setor Habitacional Chapada Imperial",
        "regiao_administrativa": "Brazlândia",
        "latitude": -15.6020,
        "longitude": -48.2150,
        "organizador": "Reserva Chapada Imperial",
        "gratuito": False,
        "preco_minimo": 120.0,
        "imagem_url": "https://images.unsplash.com/photo-1469474968028-56623f02e42e?w=800&q=80",
        "url_evento": "https://chapadaimperial.com.br",
        "descricao": (
            "Maior reserva particular do Distrito Federal com mais de 30 cachoeiras naturais preservadas. "
            "Trekking ecológico guiado de 3km a 4km, banho de cachoeira em poços límpidos, arvorismo, tirolesa "
            "e almoço típico no fogão a lenha incluso no day use."
        ),
    },
    {
        "slug": "salto-do-tororo-trekking-rapel",
        "nome_evento": "Trekking Ecológico e Rapel no Salto do Tororó",
        "categoria": "Ecoturismo & Aventura",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "08:30",
        "hora_fim": "15:00",
        "local_nome": "Cachoeira Salto do Tororó",
        "endereco": "DF-140 km 6, Setor Habitacional Tororó",
        "bairro": "Tororó",
        "regiao_administrativa": "Santa Maria",
        "latitude": -15.9810,
        "longitude": -47.8860,
        "organizador": "Coletivo de Ecoturismo Candango",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1551632811-561732d1e306?w=800&q=80",
        "url_evento": "https://turismo.df.gov.br/salto-do-tororo/",
        "descricao": (
            "Trilha rústica de nível moderado por mata nativa até a imponente queda d'água de 18 metros do Salto do Tororó. "
            "Ponto de encontro tradicional de amantes de trekking, banho refrescante de cachoeira e prática esportiva de rapel aquático."
        ),
    },
    {
        "slug": "flona-trilhas-mata-mountain-bike",
        "nome_evento": "Circuito de Trilhas na Mata e Mountain Bike na FLONA Brasília",
        "categoria": "Ecoturismo & Natureza Ativa",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "07:30",
        "hora_fim": "16:00",
        "local_nome": "Floresta Nacional de Brasília (FLONA)",
        "endereco": "BR-070 km 01, Setor Habitacional Primavera",
        "bairro": "Floresta Nacional",
        "regiao_administrativa": "Taguatinga",
        "latitude": -15.7550,
        "longitude": -48.0750,
        "organizador": "Instituto Chico Mendes de Conservação da Biodiversidade (ICMBio)",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1441974231531-c6227db76b6e?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Unidade de conservação federal com 9.000 hectares de Cerrado nativo. "
            "Oferece 4 circuitos demarcados de trilhas de caminhada e mountain bike (MTB) de 5km a 44km, "
            "nascentes preservadas, observação de aves e áreas de descanso arborizadas."
        ),
    },
    {
        "slug": "parque-olhos-dagua-trilha-nascentes",
        "nome_evento": "Trilha das Nascentes e Banho de Floresta no Parque Olhos D'Água",
        "categoria": "Ecoturismo & Natureza Ativa",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "07:00",
        "hora_fim": "18:00",
        "local_nome": "Parque Ecológico Olhos D'Água",
        "endereco": "SQN 413 / 414, Asa Norte",
        "bairro": "Asa Norte",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7485,
        "longitude": -47.8835,
        "organizador": "Instituto Brasília Ambiental (IBRAM)",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1448375240586-882707db888b?w=800&q=80",
        "url_evento": "https://www.ibram.df.gov.br/",
        "descricao": (
            "Oásis verde no coração da Asa Norte com a famosa Trilha do Bosque de 2 km, "
            "Lagoa do Sapo alimentada por nascentes cristalinas, mirante de pássaros, "
            "micos-estrela em habitat livre e gramados para yoga e piquenique ecológico."
        ),
    },
    {
        "slug": "ermida-dom-bosco-trilha-orla",
        "nome_evento": "Trilha Ecológica do Mirante e Pôr do Sol na Ermida Dom Bosco",
        "categoria": "Ecoturismo & Natureza Ativa",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "08:00",
        "hora_fim": "19:00",
        "local_nome": "Parque Ecológico Dom Bosco (Ermida)",
        "endereco": "Estrada Parque Dom Bosco, QL 30 / 32, Lago Sul",
        "bairro": "Setor de Habitações Individuais Sul",
        "regiao_administrativa": "Lago Sul",
        "latitude": -15.8270,
        "longitude": -47.7980,
        "organizador": "Instituto Brasília Ambiental (IBRAM)",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1501785888041-af3ef285b470?w=800&q=80",
        "url_evento": "https://www.ibram.df.gov.br/parque-ecologico-dom-bosco/",
        "descricao": (
            "Caminhada pela orla rústica do Lago Paranoá, trilhas em declive por vegetação de Cerrado rupestre, "
            "deck de madeira para contemplação e o pôr do sol mais icônico de Brasília ao lado da histórica capela de Oscar Niemeyer."
        ),
    },
    {
        "slug": "parque-das-garcas-observacao-aves",
        "nome_evento": "Passeio Ecológico na Ponta do Lago e Observação de Aves Silvestres",
        "categoria": "Ecoturismo & Natureza Ativa",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "08:00",
        "hora_fim": "18:00",
        "local_nome": "Parque Ecológico das Garças",
        "endereco": "SHIN QL 15, Ponta da Península do Lago Norte",
        "bairro": "Setor de Habitações Individuais Norte",
        "regiao_administrativa": "Lago Norte",
        "latitude": -15.7220,
        "longitude": -47.8450,
        "organizador": "Instituto Brasília Ambiental (IBRAM)",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1506744038136-46273834b3fb?w=800&q=80",
        "url_evento": "https://www.ibram.df.gov.br/",
        "descricao": (
            "Refúgio ecológico tranquilo na ponta norte da orla do Lago Paranoá. "
            "Extenso bosque com trilhas na grama, ponto de observação de garças brancas, martins-pescadores e tucanos, "
            "com acesso suave à água límpida para prática de caiaque e contemplação."
        ),
    },
    {
        "slug": "prainha-lago-norte-trilha-sensorial",
        "nome_evento": "Trilha Sensorial Ribeirinha e Piquenique Ecológico na Prainha",
        "categoria": "Ecoturismo & Natureza Ativa",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "08:30",
        "hora_fim": "17:30",
        "local_nome": "Monumento Natural Prainha do Lago Norte",
        "endereco": "SHIN QL 16 / Trecho ML 7, Lago Norte",
        "bairro": "Setor de Habitações Individuais Norte",
        "regiao_administrativa": "Lago Norte",
        "latitude": -15.7280,
        "longitude": -47.8380,
        "organizador": "Instituto Brasília Ambiental (IBRAM)",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1544551763-46a013bb70d5?w=800&q=80",
        "url_evento": "https://www.ibram.df.gov.br/",
        "descricao": (
            "Ponto de encontro ecológico com praia natural de areia doce e águas calmas no Lago Norte. "
            "Bosque de árvores nativas com sombra densa, trilha de caminhada plana às margens do lago "
            "e estrutura perfeita para passar o dia em contato direto com a natureza."
        ),
    },
    {
        "slug": "parque-ecologico-aguas-claras",
        "nome_evento": "Trilha Ecológica, Cooper e Observação do Cerrado no Parque de Águas Claras",
        "categoria": "Ecoturismo & Natureza Ativa",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "06:30",
        "hora_fim": "20:00",
        "local_nome": "Parque Ecológico de Águas Claras",
        "endereco": "Avenida das Castanheiras (entre Quadras 301 e 104-106)",
        "bairro": "Águas Claras",
        "regiao_administrativa": "Águas Claras",
        "latitude": -15.8342,
        "longitude": -48.0279,
        "organizador": "Instituto Brasília Ambiental (IBRAM)",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1511497584788-876760111969?w=800&q=80",
        "url_evento": "https://www.ibram.df.gov.br/",
        "descricao": (
            "Principal pulmão verde de Águas Claras, com trilhas arborizadas, lagoas naturais, "
            "pista de cooper, ciclovia interna, mirante e áreas sombreadas para piquenique em família."
        ),
    },
    {
        "slug": "parque-saburo-onoyama-taguatinga",
        "nome_evento": "Caminhada na Mata de Galeria e Nascentes no Parque Saburo Onoyama",
        "categoria": "Ecoturismo & Natureza Ativa",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "07:00",
        "hora_fim": "18:00",
        "local_nome": "Parque Ecológico Saburo Onoyama",
        "endereco": "Setor C Sul, QSD AE QSC 26, Lote 10",
        "bairro": "Taguatinga Sul",
        "regiao_administrativa": "Taguatinga",
        "latitude": -15.8475,
        "longitude": -48.0531,
        "organizador": "Instituto Brasília Ambiental (IBRAM)",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1470071459604-3b5ec3a7fe05?w=800&q=80",
        "url_evento": "https://www.ibram.df.gov.br/",
        "descricao": (
            "Parque tradicional de Taguatinga Sul com trilhas em meio à mata de galeria, "
            "nascentes preservadas do Córrego Cortado, árvores frutíferas e áreas de descanso ao ar livre."
        ),
    },
    {
        "slug": "parque-sucupira-planaltina",
        "nome_evento": "Trilha do Cerrado Nativo e Caminhada Ecológica no Parque Sucupira",
        "categoria": "Ecoturismo & Natureza Ativa",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "07:00",
        "hora_fim": "18:00",
        "local_nome": "Parque Ecológico Sucupira",
        "endereco": "Área Norte de Planaltina (próximo à FUP/UnB e ESECAE)",
        "bairro": "Planaltina",
        "regiao_administrativa": "Planaltina",
        "latitude": -15.6012,
        "longitude": -47.6583,
        "organizador": "Instituto Brasília Ambiental (IBRAM)",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1441974231531-c6227db76b6e?w=800&q=80",
        "url_evento": "https://www.ibram.df.gov.br/",
        "descricao": (
            "Unidade de conservação vizinha à Estação Ecológica de Águas Emendadas, com trilhas interpretativas "
            "de Cerrado típico, flora nativa preservada e espaço comunitário de educação ambiental."
        ),
    },
    {
        "slug": "jardim-botanico-brasilia-trilhas",
        "nome_evento": "Trilha Ecológica e Roteiro do Cerrado no Jardim Botânico de Brasília",
        "categoria": "Ecoturismo & Natureza Ativa",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "09:00",
        "hora_fim": "17:00",
        "local_nome": "Jardim Botânico de Brasília (JBB)",
        "endereco": "SMDB, Estrada Parque Cabeça de Veado (EPCV, DF-035)",
        "bairro": "Lago Sul",
        "regiao_administrativa": "Jardim Botânico",
        "latitude": -15.8747,
        "longitude": -47.8350,
        "organizador": "Governo do DF / Jardim Botânico de Brasília",
        "gratuito": False,
        "preco_minimo": 5.0,
        "imagem_url": "https://images.unsplash.com/photo-1448375240586-882707db888b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Mais de 500 hectares abertos à visitação com trilhas ecológicas (Trilha Krahô e Trilha da Mata), "
            "orquidário, jardins temáticos e rica biodiversidade do Cerrado. Entrada R$ 5 (gratuita aos domingos)."
        ),
    },
    {
        "slug": "parque-burle-marx-noroeste",
        "nome_evento": "Trilhas no Cerrado, Quadras e Lazer no Parque Ecológico Burle Marx",
        "categoria": "Ecoturismo & Natureza Ativa",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "06:30",
        "hora_fim": "19:00",
        "local_nome": "Parque Ecológico Burle Marx",
        "endereco": "Entre a Asa Norte e o Setor Noroeste (W9 Norte)",
        "bairro": "Setor Noroeste",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7448,
        "longitude": -47.9088,
        "organizador": "Instituto Brasília Ambiental (IBRAM)",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1441974231531-c6227db76b6e?w=800&q=80",
        "url_evento": "https://www.ibram.df.gov.br/",
        "descricao": (
            "Corredor ecológico de Cerrado preservado entre o Noroeste e a Asa Norte, com trilhas de caminhada, "
            "quadras poliesportivas e de areia, parquinhos e mirantes naturais."
        ),
    },
    {
        "slug": "parque-tres-meninas-samambaia",
        "nome_evento": "Trilha Ecológica e Memória Rural no Parque Três Meninas",
        "categoria": "Ecoturismo & Natureza Ativa",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "07:00",
        "hora_fim": "18:00",
        "local_nome": "Parque Ecológico Três Meninas",
        "endereco": "QR 611, Samambaia Norte",
        "bairro": "Samambaia Norte",
        "regiao_administrativa": "Samambaia",
        "latitude": -15.8622,
        "longitude": -48.0975,
        "organizador": "Instituto Brasília Ambiental (IBRAM)",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1448375240586-882707db888b?w=800&q=80",
        "url_evento": "https://www.ibram.df.gov.br/",
        "descricao": (
            "Parque tradicional de Samambaia unindo preservação ambiental do Cerrado, a histórica Vila das Bonecas, "
            "ciclovia, pista de skate e áreas sombreadas para lazer comunitário."
        ),
    },
    {
        "slug": "parque-veredinha-brazlandia",
        "nome_evento": "Caminhada Ecológica e Orla do Lago no Parque Veredinha",
        "categoria": "Ecoturismo & Natureza Ativa",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "07:00",
        "hora_fim": "18:00",
        "local_nome": "Parque Ecológico Veredinha",
        "endereco": "Entre as Quadras 3 e 12, Setor Tradicional de Brazlândia",
        "bairro": "Brazlândia",
        "regiao_administrativa": "Brazlândia",
        "latitude": -15.6762,
        "longitude": -48.2035,
        "organizador": "Instituto Brasília Ambiental (IBRAM)",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1501785888041-af3ef285b470?w=800&q=80",
        "url_evento": "https://www.ibram.df.gov.br/",
        "descricao": (
            "Protege nascentes e veredas junto ao cartão-postal do Lago Veredinha, com trilhas leves, "
            "playgrounds ecológicos e pistas de caminhada à beira d'água."
        ),
    },
    {
        "slug": "parque-do-cortado-taguatinga",
        "nome_evento": "Trilhas em Passarelas Suspensas e Nascentes no Parque do Cortado",
        "categoria": "Ecoturismo & Natureza Ativa",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "07:00",
        "hora_fim": "17:30",
        "local_nome": "Parque Ecológico do Cortado",
        "endereco": "QNJ / QNL, Taguatinga Norte",
        "bairro": "Taguatinga Norte",
        "regiao_administrativa": "Taguatinga",
        "latitude": -15.8095,
        "longitude": -48.0748,
        "organizador": "Instituto Brasília Ambiental (IBRAM)",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1511497584788-876760111969?w=800&q=80",
        "url_evento": "https://www.ibram.df.gov.br/",
        "descricao": (
            "Unidade de conservação urbana em Taguatinga protegendo nascentes do Córrego Cortado, com passarelas "
            "suspensas sobre a mata ciliar, pequenas quedas d'água e trilhas sombreadas."
        ),
    },
    {
        "slug": "parque-ecologico-riacho-fundo",
        "nome_evento": "Caminhada na Mata e Lazer Ambiental no Parque Ecológico do Riacho Fundo",
        "categoria": "Ecoturismo & Natureza Ativa",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "07:00",
        "hora_fim": "18:00",
        "local_nome": "Parque Ecológico do Riacho Fundo",
        "endereco": "QN 7 / Área Especial, Riacho Fundo I",
        "bairro": "Riacho Fundo I",
        "regiao_administrativa": "Riacho Fundo",
        "latitude": -15.8822,
        "longitude": -48.0167,
        "organizador": "Instituto Brasília Ambiental (IBRAM)",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1470071459604-3b5ec3a7fe05?w=800&q=80",
        "url_evento": "https://www.ibram.df.gov.br/",
        "descricao": (
            "Área verde de preservação do Cerrado no Riacho Fundo I, com trilhas ecológicas, quadras e "
            "espaço de convivência ao ar livre."
        ),
    },
    {
        "slug": "cachoeira-pipiripau-planaltina",
        "nome_evento": "Trilha e Banho na Cachoeira do Pipiripau / Mestre d'Armas",
        "categoria": "Ecoturismo & Cachoeiras",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "08:00",
        "hora_fim": "16:30",
        "local_nome": "Área Rural do Ribeirão Pipiripau (Planaltina)",
        "endereco": "BR-020 / Núcleo Rural Pipiripau, Planaltina",
        "bairro": "Núcleo Rural Pipiripau",
        "regiao_administrativa": "Planaltina",
        "latitude": -15.5612,
        "longitude": -47.5528,
        "organizador": "Ecoturismo Rural de Planaltina",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1432405972618-c60b0225b8f9?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Roteiro rural e ecológico na região do Pipiripau em Planaltina, com quedas d'água em meio à mata "
            "de galeria e paisagens preservadas do Planalto Central."
        ),
    },
]


@dataclass
class MetricasEcoturismo:
    """Métricas de observabilidade para a malha de ecoturismo e natureza do DF."""

    executado_em: str = ""
    eventos_validos: int = 0
    total_coletados: int = 0
    total_duplicatas: int = 0
    total_gratuitos: int = 0
    total_cachoeiras_aventura: int = 0
    total_parques_trilhas: int = 0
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


def _gerar_hash_conteudo(evento: dict[str, Any]) -> str:
    campos = [
        str(evento.get("nome_evento", "")),
        str(evento.get("data_inicio", "")),
        str(evento.get("hora_inicio", "")),
        str(evento.get("local_nome", "")),
        str(evento.get("url_evento", "")),
    ]
    payload = "|".join(campos).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _calcular_proximo_dia_semana(ref_date: datetime, dia_semana_alvo: int) -> datetime:
    dias_a_frente = (dia_semana_alvo - ref_date.weekday()) % 7
    if dias_a_frente == 0 and ref_date.hour >= 20:
        dias_a_frente = 7
    return ref_date + timedelta(days=dias_a_frente)


def coletar_eventos_ecoturismo_natureza(
    ref_date: datetime | None = None,
    limite: int | None = None,
) -> list[dict[str, Any]]:
    """Gera eventos de ecoturismo e natureza ativa no DF com datas dinâmicas."""
    agora = ref_date or datetime.now(TZ_BRASILIA)
    coletado_em = agora.isoformat(timespec="seconds")

    eventos: list[dict[str, Any]] = []

    for item in ATRATIVOS_ECOTURISMO:
        dia_alvo = item.get("dia_semana_alvo", 5)
        dt_alvo = _calcular_proximo_dia_semana(agora, dia_alvo)

        data_iso = dt_alvo.strftime("%Y-%m-%d")
        dia_semana = DIAS_SEMANA_PT[dt_alvo.weekday()]

        slug = item["slug"]
        id_evento = f"eco-{slug}-{data_iso}"

        registro: dict[str, Any] = {
            "id_evento": id_evento,
            "fonte": "ecoturismo_natureza",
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

    logger.info("Ecoturismo gerou %d eventos ecológicos no DF", len(eventos))
    return eventos


def coletar_eventos_ecoturismo_com_metricas(
    permitir_fallback: bool = True,
    limite: int | None = None,
) -> tuple[list[dict[str, Any]], MetricasEcoturismo]:
    """Coleta eventos de ecoturismo com rastreamento de métricas e telemetria."""
    inicio_perf = time.perf_counter()
    agora_iso = datetime.now(TZ_BRASILIA).isoformat(timespec="seconds")
    metricas = MetricasEcoturismo(executado_em=agora_iso)
    metricas.tentativa_rede = False
    metricas.sucesso_rede = False
    metricas.origem_tipo = "recorrente"
    metricas.usou_fallback = False

    hoje_iso = agora_iso[:10]
    eventos = coletar_eventos_ecoturismo_natureza(limite=limite)
    metricas.total_coletados = len(eventos)

    itens_validos: list[dict[str, Any]] = []
    vistos: set[str] = set()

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
        if "Cachoeiras" in cat or "Aventura" in cat:
            metricas.total_cachoeiras_aventura += 1
        else:
            metricas.total_parques_trilhas += 1

        itens_validos.append(ev)

    metricas.eventos_validos = len(itens_validos)
    metricas.duracao_segundos = round(time.perf_counter() - inicio_perf, 3)
    metricas.distribuicao_ra = dict(Counter(it.get("regiao_administrativa", "Plano Piloto") for it in itens_validos))
    metricas.distribuicao_categoria = dict(Counter(it.get("categoria", "Ecoturismo & Natureza Ativa") for it in itens_validos))

    return itens_validos, metricas


def salvar_csv_ecoturismo(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_ecoturismo_brasilia.csv")
    return salvar_csv_eventos(eventos, destino)


def salvar_json_ecoturismo(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_ecoturismo_brasilia.json")
    return salvar_json_eventos(eventos, destino)


def salvar_metricas_ecoturismo(metricas: MetricasEcoturismo, caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_ecoturismo_brasilia_metricas.json")
    return salvar_metricas_json(metricas, destino)


def despublicar_ecoturismo_vencidos_supabase(
    hoje_iso: str | None = None,
    nome_tabela: str = "eventos_brasilia",
) -> int:
    """Marca eventos vencidos de ecoturismo como `publicado=false` no Supabase."""
    return despublicar_eventos_vencidos_supabase(
        nome_tabela=nome_tabela,
        hoje_iso=hoje_iso,
        fontes_escopo=("ecoturismo_natureza",),
        log=logger,
    )


def sincronizar_supabase_ecoturismo(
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
        fontes_escopo=("ecoturismo_natureza",),
        log=logger,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Coletor Ecoturismo, Cachoeiras e Natureza Ativa DF")
    parser.add_argument("--csv", default="dados/scraper/eventos_ecoturismo_brasilia.csv", help="Caminho do CSV de saída")
    parser.add_argument("--json", default="dados/scraper/eventos_ecoturismo_brasilia.json", help="Caminho do JSON de saída")
    parser.add_argument("--limite", type=int, default=None, help="Limite de eventos a gerar")
    parser.add_argument("--sem-supabase", action="store_true", help="Não sincroniza com o Supabase.")
    parser.add_argument("--salvar-metricas", action="store_true", help="Grava arquivo de métricas.")
    parser.add_argument("--verbose", action="store_true", help="Log detalhado.")
    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    eventos, metricas = coletar_eventos_ecoturismo_com_metricas(limite=args.limite)
    if not eventos:
        logger.warning("Nenhum evento de ecoturismo gerado.")
        return 1

    salvar_csv_ecoturismo(eventos, Path(args.csv))
    salvar_json_ecoturismo(eventos, Path(args.json))

    if args.salvar_metricas:
        p_met = salvar_metricas_ecoturismo(metricas)
        logger.info(f"Métricas gravadas em {p_met}")

    if not args.sem_supabase:
        qtd = sincronizar_supabase_ecoturismo(eventos)
        logger.info(f"Sincronizados {qtd} eventos de ecoturismo no Supabase.")

    print(f"Sucesso: {len(eventos)} eventos de Ecoturismo e Natureza gerados no DF.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
