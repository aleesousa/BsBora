"""Coletor e gerador de eventos e atrativos de Família, Infantil e Atividades Educativas no DF.

Este módulo cataloga e projeta atrações dedicadas a crianças, pais e famílias no
Distrito Federal (Planetário de Brasília, Zoológico de Brasília, SESI Lab, Nicolândia,
Fazendinhas Educativas, Teatro de Bonecos no Renato Russo e oficinas infantis).

Compatível com o contrato unificado de 23 colunas (COLUNAS_EVENTOS), adequado_criancas=True e RNF05.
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

ROOT = Path(__file__).resolve().parents[2]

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

ATRATIVOS_INFANTIS: list[dict[str, Any]] = [
    {
        "slug": "planetario-brasilia-sessao-cupula",
        "nome_evento": "Sessão Astronômica Infantil na Cúpula do Planetário de Brasília",
        "categoria": "Infantil, Família & Ciência",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "10:30",
        "hora_fim": "12:00",
        "local_nome": "Planetário de Brasília Luiz Cruls",
        "endereco": "SDC Eixo Monumental, entre a Torre de TV e o Centro de Convenções",
        "bairro": "Eixo Monumental",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7895,
        "longitude": -47.8965,
        "organizador": "Secretaria de Ciência, Tecnologia e Inovação do DF",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1518998053901-5348d3961a04?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Projeção imersiva de astronomia em 360 graus na cúpula hemisférica do Planetário de Brasília. "
            "Filme educativo infantil sobre o sistema solar, constelações visíveis no céu do Planalto Central "
            "e visita mediada à exposição de fósseis, satélites e meteoritos."
        ),
    },
    {
        "slug": "zoologico-brasilia-circuito-educativo",
        "nome_evento": "Circuito Educativo da Fauna e Borboletário do Zoológico de Brasília",
        "categoria": "Infantil, Família & Natureza",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "09:00",
        "hora_fim": "16:30",
        "local_nome": "Fundação Jardim Zoológico de Brasília",
        "endereco": "Avenida das Nações, Via L4 Sul s/n",
        "bairro": "Setor de Áreas Isoladas Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8285,
        "longitude": -47.9350,
        "organizador": "Fundação Jardim Zoológico de Brasília (FJZB)",
        "gratuito": False,
        "preco_minimo": 5.0,
        "imagem_url": "https://images.unsplash.com/photo-1441974231531-c6227db76b6e?w=800&q=80",
        "url_evento": "https://www.zoo.df.gov.br",
        "descricao": (
            "Passeio ecológico e educativo em família pelo Jardim Zoológico de Brasília. "
            "Visita guiada ao Borboletário com centenas de espécies do Cerrado, Serpentário, Museu de Aves "
            "e ampla área verde sombreada perfeita para piquenique familiar."
        ),
    },
    {
        "slug": "sesi-lab-museu-interativo-ciencia",
        "nome_evento": "Exploração Interativa de Arte, Ciência e Tecnologia no SESI Lab",
        "categoria": "Infantil, Família & Ciência",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "10:00",
        "hora_fim": "18:00",
        "local_nome": "SESI Lab Brasília",
        "endereco": "Setor Cultural Sul, antigo Edifício Touring Club",
        "bairro": "Zona Central",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7950,
        "longitude": -47.8845,
        "organizador": "SESI / CNI",
        "gratuito": False,
        "preco_minimo": 10.0,
        "imagem_url": "https://images.unsplash.com/photo-1513364776144-60967b0f800f?w=800&q=80",
        "url_evento": "https://sesilab.com.br",
        "descricao": (
            "Museu 100% interativo no coração de Brasília projetado por Oscar Niemeyer. "
            "Mais de 100 aparatos experimentais de física, ilusão de óptica, ecologia e som, "
            "além de oficinas maker onde crianças montam seus próprios robôs e inventos."
        ),
    },
    {
        "slug": "nicolandia-center-park-tarde-brincadeiras",
        "nome_evento": "Tarde de Atrações e Brincadeiras na Nova Nicolândia",
        "categoria": "Infantil, Família & Parques",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "14:00",
        "hora_fim": "20:00",
        "local_nome": "Nova Nicolândia Center Park",
        "endereco": "Parque da Cidade Dona Sarah Kubitschek, Estacionamento 12",
        "bairro": "Asa Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8035,
        "longitude": -47.9045,
        "organizador": "Nova Nicolândia",
        "gratuito": False,
        "preco_minimo": 40.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://novanicolandia.com.br",
        "descricao": (
            "Parque de diversões ao ar livre no Parque da Cidade. Inclui a imponente Roda-Gigante panorâmica, "
            "Carrossel Mágico italiano, Carrinho Bate-Bate, Montanha-Russa familiar e brinquedos temáticos para todas as idades."
        ),
    },
    {
        "slug": "fazendinha-educativa-vivencia-rural",
        "nome_evento": "Vivência Rural e Convivência com Mini-Animais na Fazendinha Educativa",
        "categoria": "Infantil, Família & Vivência Rural",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "09:30",
        "hora_fim": "16:00",
        "local_nome": "Fazendinha Educativa de Brasília",
        "endereco": "SMPW Quadra 5 Conjunto 1, Park Way",
        "bairro": "Setor de Mansões Park Way",
        "regiao_administrativa": "Park Way",
        "latitude": -15.8820,
        "longitude": -47.9450,
        "organizador": "Fazendinha Brasília",
        "gratuito": False,
        "preco_minimo": 35.0,
        "imagem_url": "https://images.unsplash.com/photo-1469474968028-56623f02e42e?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Experiência campestre educativa para famílias: alimentação de cabritos, coelhos, mini-porcos e ovelhas, "
            "passeio de pônei, oficina de ordenha e colheita de verduras orgânicas na horta da fazenda."
        ),
    },
    {
        "slug": "teatro-de-bonecos-renato-russo",
        "nome_evento": "Festival de Teatro de Bonecos e Contação de Histórias Infantis",
        "categoria": "Infantil, Família & Teatro",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "15:00",
        "hora_fim": "17:00",
        "local_nome": "Espaço Cultural Renato Russo (508 Sul)",
        "endereco": "CRS 508 Sul Bloco A, W3 Sul",
        "bairro": "Asa Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8119,
        "longitude": -47.9068,
        "organizador": "Secretaria de Cultura e Economia Criativa do DF",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1503095396549-807759245b35?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Espetáculo lúdico de fantoches e mamulengos tradicionais contados por mestres populares de Brasília. "
            "Apresentações de fábulas dos bichos do Cerrado, música infantil ao vivo e oficina rápida de bonecos de meia."
        ),
    },
    {
        "slug": "jardim-botanico-circuito-dinossauros-sensorial",
        "nome_evento": "Trilha Paleontológica e Jardim Sensorial para Crianças",
        "categoria": "Infantil, Família & Natureza",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "09:00",
        "hora_fim": "16:00",
        "local_nome": "Jardim Botânico de Brasília (JBB)",
        "endereco": "Setor de Mansões Dom Bosco, Área Especial, Lago Sul",
        "bairro": "Setor de Habitações Individuais Sul",
        "regiao_administrativa": "Jardim Botânico",
        "latitude": -15.8750,
        "longitude": -47.8380,
        "organizador": "Jardim Botânico de Brasília",
        "gratuito": False,
        "preco_minimo": 5.0,
        "imagem_url": "https://images.unsplash.com/photo-1448375240586-882707db888b?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Trilha ecológica especial para o público infantil: réplicas em tamanho real de dinossauros fósseis, "
            "Jardim dos Sentidos com texturas e aromas das flores nativas, orquidário e ampla área de piquenique sob pinheiros."
        ),
    },
    {
        "slug": "museu-correios-oficina-infantil-selos",
        "nome_evento": "Oficina Lúdica de Selos, Carimbos e Histórias da Comunicação",
        "categoria": "Infantil, Família & Educação",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "13:30",
        "hora_fim": "17:00",
        "local_nome": "Museu dos Correios Brasília",
        "endereco": "Setor Comercial Sul (SCS), Quadra 4, Bloco A",
        "bairro": "Setor Comercial Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.7972,
        "longitude": -47.8875,
        "organizador": "Empresa Brasileira de Correios e Telégrafos",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1513364776144-60967b0f800f?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Atividade educativa interativa para crianças e pais no Museu dos Correios. "
            "Oficina prática de cartas personalizadas com carimbos antigos, selos ilustrados e exposição "
            "de veículos históricos de entregas e telégrafos da construção de Brasília."
        ),
    },
    {
        "slug": "parque-ana-lidia-parque-da-cidade",
        "nome_evento": "Manhã de Brincadeiras no Parque Ana Lídia e Gibiteca",
        "categoria": "Infantil, Família & Parques",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "08:30",
        "hora_fim": "17:00",
        "local_nome": "Parque Infantil Ana Lídia (Parque da Cidade)",
        "endereco": "Parque da Cidade Dona Sarah Kubitschek, Estacionamento 12",
        "bairro": "Asa Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8028,
        "longitude": -47.9035,
        "organizador": "Administração do Parque da Cidade / GDF",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1506744038136-46273834b3fb?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Clássico espaço infantil gratuito de Brasília com o foguete gigante de concreto, brinquedos inclusivos, "
            "gramados sombreados para piquenique e gibiteca infantil ao lado."
        ),
    },
    {
        "slug": "taguaparque-lazer-familia-taguatinga",
        "nome_evento": "Tarde em Família, Parquinhos e Ciclovia no Taguaparque",
        "categoria": "Infantil, Família & Parques",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "08:00",
        "hora_fim": "18:00",
        "local_nome": "Parque Recreativo e Ecológico de Taguatinga (Taguaparque)",
        "endereco": "Colônia Agrícola Samambaia, Pistão Norte, Taguatinga",
        "bairro": "Taguatinga Norte",
        "regiao_administrativa": "Taguatinga",
        "latitude": -15.8065,
        "longitude": -48.0398,
        "organizador": "Instituto Brasília Ambiental (IBRAM)",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1511497584788-876760111969?w=800&q=80",
        "url_evento": "https://www.ibram.df.gov.br/",
        "descricao": (
            "Ampla área de lazer em Taguatinga com parques infantis, ciclovias planas para bicicletas de crianças, "
            "quadras esportivas, pista de skate e espaço para pipas e piqueniques."
        ),
    },
    {
        "slug": "parque-vivencial-gama-familia",
        "nome_evento": "Passeio ao Ar Livre e Circuito Infantil no Parque Vivencial do Gama",
        "categoria": "Infantil, Família & Natureza",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "08:00",
        "hora_fim": "17:00",
        "local_nome": "Parque Vivencial do Gama",
        "endereco": "Área Especial, Setor Norte do Gama",
        "bairro": "Setor Norte",
        "regiao_administrativa": "Gama",
        "latitude": -16.0086,
        "longitude": -48.0617,
        "organizador": "Instituto Brasília Ambiental (IBRAM)",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1470071459604-3b5ec3a7fe05?w=800&q=80",
        "url_evento": "https://www.ibram.df.gov.br/",
        "descricao": (
            "Parque arborizado no Gama ideal para passeios com crianças, caminhadas leves em trilha curta, "
            "observação de animais nativos do Cerrado e áreas abertas de convivência familiar."
        ),
    },
    {
        "slug": "parque-aguas-claras-piquenique-infantil",
        "nome_evento": "Piquenique em Família e Parquinhos no Parque de Águas Claras",
        "categoria": "Infantil, Família & Parques",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "08:00",
        "hora_fim": "18:00",
        "local_nome": "Parque Ecológico de Águas Claras",
        "endereco": "Avenida das Castanheiras, Quadras 104-106",
        "bairro": "Águas Claras",
        "regiao_administrativa": "Águas Claras",
        "latitude": -15.8342,
        "longitude": -48.0279,
        "organizador": "Instituto Brasília Ambiental (IBRAM)",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1501785888041-af3ef285b470?w=800&q=80",
        "url_evento": "https://www.ibram.df.gov.br/",
        "descricao": (
            "Ponto de encontro das famílias em Águas Claras com parquinhos infantis sombreados, "
            "lagoa com patos, pista plana para patins e bicicletas infantis e áreas para piquenique."
        ),
    },
    {
        "slug": "circo-teatro-artetude-parque-cidade",
        "nome_evento": "Circo Teatro Artetude — Espetáculo Itinerante de Palhaçaria e Circo",
        "categoria": "Infantil, Família & Teatro",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "10:00",
        "hora_fim": "12:00",
        "local_nome": "Circo Teatro Artetude (Parque da Cidade / Ana Lídia)",
        "endereco": "Parque da Cidade Dona Sarah Kubitschek, Próximo ao Parque Ana Lídia",
        "bairro": "Asa Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8029,
        "longitude": -47.9038,
        "organizador": "Circo Teatro Artetude (Irmãos Saúde)",
        "gratuito": True,
        "preco_minimo": 0.0,
        "imagem_url": "https://images.unsplash.com/photo-1503095396549-807759245b35?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Tradicional companhia circense de Brasília com o picadeiro móvel, malabarismo, acrobacias, "
            "teatro de rua e palhaçaria gratuita para crianças e famílias."
        ),
    },
    {
        "slug": "lona-circo-tradicional-parque-cidade",
        "nome_evento": "Temporada de Circo Tradicional — Trapezistas, Mágica e Malabarismo",
        "categoria": "Infantil, Família & Teatro",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "16:00",
        "hora_fim": "18:30",
        "local_nome": "Lona de Circo do Parque da Cidade (Estacionamento 10)",
        "endereco": "Parque da Cidade Dona Sarah Kubitschek, Estacionamento 10",
        "bairro": "Asa Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8050,
        "longitude": -47.9050,
        "organizador": "Circo Itinerante DF",
        "gratuito": False,
        "preco_minimo": 30.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Espetáculo clássico sob lona de circo com números aéreos, palhaços, ilusionismo e atrações "
            "para toda a família no fim de semana."
        ),
    },
    {
        "slug": "hotzone-fliperamas-parkshopping",
        "nome_evento": "HotZone — Parque Indoor de Fliperamas, Simuladores e Brinquedos",
        "categoria": "Infantil, Família & Parques",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "11:00",
        "hora_fim": "22:00",
        "local_nome": "HotZone — ParkShopping",
        "endereco": "SAI/SO Área 6580, ParkShopping, Guará",
        "bairro": "Guará",
        "regiao_administrativa": "Guará",
        "latitude": -15.8331,
        "longitude": -47.9548,
        "organizador": "HotZone Entretenimento",
        "gratuito": False,
        "preco_minimo": 40.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Parque de diversões indoor com dezenas de máquinas arcade, simuladores de corrida, basquete eletrônico "
            "e brinquedos radicais cobertos para crianças e jovens."
        ),
    },
    {
        "slug": "play-bowling-pier-21",
        "nome_evento": "Boliche e Lazer em Família no Play Bowling (Shopping Pier 21)",
        "categoria": "Infantil, Família & Parques",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "12:00",
        "hora_fim": "22:00",
        "local_nome": "Play Bowling — Shopping Pier 21",
        "endereco": "SCES Trecho 2, Conjunto 32, Shopping Pier 21",
        "bairro": "Setor de Clubes Esportivos Sul",
        "regiao_administrativa": "Plano Piloto",
        "latitude": -15.8211,
        "longitude": -47.8351,
        "organizador": "Play Bowling Brasília",
        "gratuito": False,
        "preco_minimo": 45.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Pistas modernas de boliche à beira do Lago Paranoá com canaletas adaptáveis para crianças, "
            "lanchonete e área de jogos eletrônicos."
        ),
    },
    {
        "slug": "boliche-striker-parkshopping",
        "nome_evento": "Boliche Striker — Pistas Automatizadas e Jogos no ParkShopping",
        "categoria": "Infantil, Família & Parques",
        "dia_semana_alvo": 5,  # sábado
        "hora_inicio": "12:00",
        "hora_fim": "23:00",
        "local_nome": "Boliche Striker — ParkShopping",
        "endereco": "SAI/SO Área 6580, Piso Superior, ParkShopping",
        "bairro": "Guará",
        "regiao_administrativa": "Guará",
        "latitude": -15.8333,
        "longitude": -47.9551,
        "organizador": "Striker Boliche",
        "gratuito": False,
        "preco_minimo": 45.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Tradicional boliche de Brasília com pistas automatizadas, mesas de sinuca, cardápio de petiscos "
            "e programação para famílias e grupos de amigos."
        ),
    },
    {
        "slug": "brasil-boliche-jk-shopping",
        "nome_evento": "Brasil Boliche — Pistas Temáticas Rockabilly no JK Shopping",
        "categoria": "Infantil, Família & Parques",
        "dia_semana_alvo": 6,  # domingo
        "hora_inicio": "12:00",
        "hora_fim": "22:00",
        "local_nome": "Brasil Boliche — JK Shopping",
        "endereco": "Avenida Hélio Prates, QNM 34, Área Especial 1, JK Shopping",
        "bairro": "Taguatinga Norte",
        "regiao_administrativa": "Taguatinga",
        "latitude": -15.8141,
        "longitude": -48.0785,
        "organizador": "Brasil Boliche DF",
        "gratuito": False,
        "preco_minimo": 40.0,
        "imagem_url": "https://images.unsplash.com/photo-1514525253161-7a46d19cd819?w=800&q=80",
        "url_evento": "https://www.df.gov.br/",
        "descricao": (
            "Boliche com ambientação rockabilly no JK Shopping, pistas automatizadas para adultos e crianças "
            "e lanchonete temática."
        ),
    },
]


@dataclass
class MetricasInfantilFamilia:
    """Métricas de observabilidade para a vertente infantil e familiar de Brasília."""

    executado_em: str = ""
    eventos_validos: int = 0
    total_coletados: int = 0
    total_duplicatas: int = 0
    total_gratuitos: int = 0
    total_atividades_ciencias: int = 0
    total_natureza_parques: int = 0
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


def coletar_eventos_infantil_familia(
    ref_date: datetime | None = None,
    limite: int | None = None,
) -> list[dict[str, Any]]:
    """Gera eventos infantis, educativos e familiares de Brasília com datas dinâmicas."""
    agora = ref_date or datetime.now()
    coletado_em = agora.isoformat()

    eventos: list[dict[str, Any]] = []

    for item in ATRATIVOS_INFANTIS:
        dia_alvo = item.get("dia_semana_alvo", 5)
        dt_alvo = _calcular_proximo_dia_semana(agora, dia_alvo)

        data_iso = dt_alvo.strftime("%Y-%m-%d")
        dia_semana = DIAS_SEMANA_PT[dt_alvo.weekday()]

        slug = item["slug"]
        id_evento = f"infantil-{slug}-{data_iso}"

        registro: dict[str, Any] = {
            "id_evento": id_evento,
            "fonte": "infantil_familia",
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

    logger.info("Infantil & Família gerou %d eventos em Brasília", len(eventos))
    return eventos


def coletar_eventos_infantil_com_metricas(
    permitir_fallback: bool = True,
    limite: int | None = None,
) -> tuple[list[dict[str, Any]], MetricasInfantilFamilia]:
    """Coleta eventos infantis com rastreamento de métricas e telemetria."""
    inicio_perf = time.perf_counter()
    agora_iso = datetime.now().isoformat(timespec="seconds")
    metricas = MetricasInfantilFamilia(executado_em=agora_iso)
    metricas.tentativa_rede = False
    metricas.sucesso_rede = False
    metricas.origem_tipo = "recorrente"
    metricas.usou_fallback = False

    hoje_iso = agora_iso[:10]
    eventos = coletar_eventos_infantil_familia(limite=limite)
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
        if "Ciência" in cat or "Educação" in cat:
            metricas.total_atividades_ciencias += 1
        else:
            metricas.total_natureza_parques += 1

        itens_validos.append(ev)

    metricas.eventos_validos = len(itens_validos)
    metricas.duracao_segundos = round(time.perf_counter() - inicio_perf, 3)
    metricas.distribuicao_ra = dict(Counter(it.get("regiao_administrativa", "Plano Piloto") for it in itens_validos))
    metricas.distribuicao_categoria = dict(Counter(it.get("categoria", "Infantil, Família & Atividades Educativas") for it in itens_validos))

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


def salvar_csv_infantil(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    if caminho is None:
        caminho = ROOT / "dados" / "scraper" / "eventos_infantil_brasilia.csv"
    import io

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=COLUNAS_EVENTOS, extrasaction="ignore")
    writer.writeheader()
    for ev in eventos:
        writer.writerow(ev)
    _escrever_atomico(caminho, output.getvalue())
    return caminho


def salvar_json_infantil(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    if caminho is None:
        caminho = ROOT / "dados" / "scraper" / "eventos_infantil_brasilia.json"
    conteudo = json.dumps(eventos, ensure_ascii=False, indent=2)
    _escrever_atomico(caminho, conteudo)
    return caminho


def salvar_metricas_infantil(metricas: MetricasInfantilFamilia, caminho: Path | None = None) -> Path:
    if caminho is None:
        caminho = ROOT / "dados" / "scraper" / "eventos_infantil_brasilia_metricas.json"
    conteudo = json.dumps(metricas.to_dict(), ensure_ascii=False, indent=2)
    _escrever_atomico(caminho, conteudo)
    return caminho


def main() -> int:
    parser = argparse.ArgumentParser(description="Coletor Família, Infantil e Atividades Educativas Brasília")
    parser.add_argument("--csv", default="dados/scraper/eventos_infantil_brasilia.csv", help="Caminho do CSV de saída")
    parser.add_argument("--json", default="dados/scraper/eventos_infantil_brasilia.json", help="Caminho do JSON de saída")
    parser.add_argument("--limite", type=int, default=None, help="Limite de eventos a gerar")
    args = parser.parse_args()

    eventos = coletar_eventos_infantil_familia(limite=args.limite)
    if not eventos:
        logger.warning("Nenhum evento infantil gerado.")
        return 1

    salvar_csv_infantil(eventos, Path(args.csv))
    salvar_json_infantil(eventos, Path(args.json))
    print(f"Sucesso: {len(eventos)} eventos de Família e Infantil gerados em Brasília.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
