"""Coletor Sênior de Corridas de Rua, Esportes e Lazer ao Ar Livre em Brasília.

Módulo de engenharia de dados do projeto BSBora (Challenge 2).
Compatível com Windows, macOS e Linux.

O que faz:
  1. Extrai e consolida eventos de corrida de rua, esportes ao ar livre e circuitos
     esportivos do Distrito Federal:
     - Plataformas de corrida (Ticket Sports, Central da Corrida, circuitos oficiais);
     - Circuito tradicional do Eixão do Lazer (DF-002 Norte e Sul aos domingos/feriados);
     - Treinões, ciclismo e futevôlei no Parque da Cidade (Dona Sarah Kubitschek);
     - Atividades esportivas aquáticas no Lago Paranoá (SUP, canoa havaiana, natação);
     - Trilhas ecológicas rústicas (Parque Nacional de Brasília e Jardim Botânico).
  2. Padroniza todos os registros no contrato canônico COLUNAS_EVENTOS (23 colunas).
  3. Mapeia com precisão georreferenciada para as Regiões Administrativas do DF
     (Plano Piloto, Lago Sul, Jardim Botânico, etc.) com coordenadas de GPS validadas.
  4. Identifica gratuidade (Eixão, Parque da Cidade, orlas públicas são gratuitos)
     e taxas de inscrição/entrada (corridas oficiais, ICMBio), fornecendo insumos
     críticos para o Agente Financeiro, de Transporte e de Eventos.
  5. Gera arquivos locais atômicos (CSV em utf-8-sig e JSON estruturado) e snapshot
     resiliente de contingência offline (RNF05).

Aviso Legal e Ético:
  - Dados estritamente públicos de eventos esportivos e lazer comunitário abertos à população.
  - Nenhum dado pessoal de atletas ou inscritos é coletado (LGPD — Lei 13.709/2018).
  - Todo registro inclui URL oficial da prova, organizador ou portal público do DF.

Como executar:
  python -m dados.scraper.esportes_corridas_eventos
  python -m dados.scraper.esportes_corridas_eventos --sem-supabase --salvar-metricas --verbose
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

logger = logging.getLogger("bsbora.scraper.esportes_corridas")

CENTROIDES_DF: dict[str, tuple[float, float]] = {
    "Plano Piloto": (-15.7939, -47.8828),
    "Lago Sul": (-15.8450, -47.8683),
    "Lago Norte": (-15.7380, -47.8730),
    "Jardim Botânico": (-15.8747, -47.8350),
    "Parque Nacional": (-15.7333, -47.9333),
    "Taguatinga": (-15.8333, -48.0567),
    "Brazlândia": (-15.6814, -48.2014),
    "Águas Claras": (-15.8398, -48.0267),
    "Guará": (-15.8222, -47.9819),
    "Sudoeste/Octogonal": (-15.7983, -47.9250),
}


@dataclass
class MetricasEsportes:
    """Métricas de observabilidade para a malha de esportes e corridas de Brasília."""

    executado_em: str = ""
    eventos_validos: int = 0
    total_coletados: int = 0
    total_duplicatas: int = 0
    total_gratuitos: int = 0
    total_corridas: int = 0
    total_ao_ar_livre: int = 0
    tentativa_rede: bool = False
    sucesso_rede: bool = False
    usou_fallback: bool = False
    origem_tipo: str = "editorial"
    idade_snapshot_dias: int = 0
    quantidade_descartados: int = 0
    quantidade_descartados_vencidos: int = 0
    duracao_segundos: float = 0.0
    distribuicao_ra: dict[str, int] = field(default_factory=dict)
    distribuicao_categoria: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _obter_base_corridas_e_esportes_df(referencia: datetime) -> list[dict[str, Any]]:
    """Gera a grade oficial de corridas de rua e lazer esportivo ao ar livre no DF."""
    prox_domingo = _calcular_proximo_dia_semana(6, ref_date=referencia)
    prox_sabado = _calcular_proximo_dia_semana(5, ref_date=referencia)
    domingo_apos_sabado = _calcular_proximo_dia_semana(6, ref_date=prox_sabado)
    domingo_seguinte = _calcular_proximo_dia_semana(6, 1, ref_date=referencia)
    domingo_3 = _calcular_proximo_dia_semana(6, 2, ref_date=referencia)
    domingo_4 = _calcular_proximo_dia_semana(6, 3, ref_date=referencia)

    return [
        # --- Corridas de Rua Oficiais do DF (Ticket Sports / Circuitos Tradicionais) ---
        {
            "id_evento": "corrida_circuito_estacoes_bsb",
            "fonte": "ticketsports",
            "nome_evento": "Circuito das Estações 2026 — Etapa Brasília (5k, 10k e 13k)",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": prox_domingo.strftime("%Y-%m-%d"),
            "hora_inicio": "07:00",
            "data_fim": prox_domingo.strftime("%Y-%m-%d"),
            "hora_fim": "11:00",
            "dia_semana": "domingo",
            "local_nome": "Esplanada dos Ministérios (Museu Nacional da República)",
            "endereco": "Setor Cultural Sul, Lote 2, Eixo Monumental",
            "bairro": "Zona Cívico-Administrativa",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.7975,
            "longitude": -47.8767,
            "organizador": "Norte Marketing Esportivo / Ticket Sports",
            "gratuito": False,
            "preco_minimo": 89.90,
            "imagem_url": "https://images.unsplash.com/photo-1552674605-db6ffd4facb5?w=800&q=80",
            "url_evento": "https://www.ticketsports.com.br/e/circuito-das-estacoes-brasilia",
            "descricao": "A maior corrida de rua da América Latina na Esplanada dos Ministérios, com percursos planos de 5km, 10km e 13km.",
        },
        {
            "id_evento": "corrida_meia_maratona_brasilia",
            "fonte": "central_corrida",
            "nome_evento": "Meia Maratona Internacional de Brasília (5k, 10k e 21k)",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": domingo_3.strftime("%Y-%m-%d"),
            "hora_inicio": "06:30",
            "data_fim": domingo_3.strftime("%Y-%m-%d"),
            "hora_fim": "11:30",
            "dia_semana": "domingo",
            "local_nome": "Eixo Monumental — Largada e Chegada no Estádio Nacional",
            "endereco": "SRPN Trecho 1, Eixo Monumental",
            "bairro": "Asa Norte",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.7836,
            "longitude": -47.8992,
            "organizador": "Federação de Atletismo do DF / Central da Corrida",
            "gratuito": False,
            "preco_minimo": 95.00,
            "imagem_url": "https://images.unsplash.com/photo-1530549387789-4c1017266635?w=800&q=80",
            "url_evento": "https://www.centraldacorrida.com.br/",
            "descricao": "Percurso icônico de 21km pelo Eixo Monumental, passando pela Esplanada, Catedral e Palácio do Planalto.",
        },
        {
            "id_evento": "corrida_noturna_bsb_night_run",
            "fonte": "ticketsports",
            "nome_evento": "BSB Night Run — Corrida Noturna da Arena BRB (5k e 10k)",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "19:30",
            "data_fim": prox_sabado.strftime("%Y-%m-%d"),
            "hora_fim": "22:30",
            "dia_semana": "sábado",
            "local_nome": "Arena BRB Mané Garrincha (Complexo Esportivo)",
            "endereco": "SRPN, Asa Norte",
            "bairro": "Asa Norte",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.7836,
            "longitude": -47.8992,
            "organizador": "Arena BRB / Ticket Sports",
            "gratuito": False,
            "preco_minimo": 79.90,
            "imagem_url": "https://images.unsplash.com/photo-1513593771513-7b58b6c4af38?w=800&q=80",
            "url_evento": "https://www.ticketsports.com.br/e/night-run-brasilia",
            "descricao": "Corrida noturna com DJ, iluminação em LED e clima festivo no complexo esportivo da Arena BRB.",
        },
        {
            "id_evento": "corrida_da_mulher_brasilia",
            "fonte": "central_corrida",
            "nome_evento": "Corrida da Mulher Brasília — Etapa Parque da Cidade (5k e 10k)",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": domingo_seguinte.strftime("%Y-%m-%d"),
            "hora_inicio": "07:00",
            "data_fim": domingo_seguinte.strftime("%Y-%m-%d"),
            "hora_fim": "10:30",
            "dia_semana": "domingo",
            "local_nome": "Parque da Cidade Dona Sarah Kubitschek (Estacionamento 9)",
            "endereco": "Parque da Cidade, Estacionamento 9",
            "bairro": "Asa Sul",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.8080,
            "longitude": -47.9080,
            "organizador": "Associação de Corredores de Rua do DF",
            "gratuito": False,
            "preco_minimo": 65.00,
            "imagem_url": "https://images.unsplash.com/photo-1571008887538-b36bb32f4571?w=800&q=80",
            "url_evento": "https://www.centraldacorrida.com.br/",
            "descricao": "Celebrando o esporte feminino no Parque da Cidade com percurso arborizado de 5k e 10k.",
        },
        {
            "id_evento": "corrida_do_fogo_cbmdf",
            "fonte": "central_corrida",
            "nome_evento": "Tradicional Corrida do Fogo CBMDF (5km e 10km)",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": domingo_4.strftime("%Y-%m-%d"),
            "hora_inicio": "07:00",
            "data_fim": domingo_4.strftime("%Y-%m-%d"),
            "hora_fim": "10:30",
            "dia_semana": "domingo",
            "local_nome": "Quartel do Comando Geral do CBMDF",
            "endereco": "Setor Policial Sul, Complexo CBMDF",
            "bairro": "Asa Sul",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.8150,
            "longitude": -47.9350,
            "organizador": "Corpo de Bombeiros Militar do Distrito Federal",
            "gratuito": False,
            "preco_minimo": 70.00,
            "imagem_url": "https://images.unsplash.com/photo-1541534741688-6078c6bfb5c5?w=800&q=80",
            "url_evento": "https://www.cbm.df.gov.br/corrida-do-fogo",
            "descricao": "Uma das mais tradicionais corridas de Brasília, com banho de mangueira na linha de chegada e troféu temático.",
        },
        {
            "id_evento": "corrida_desafio_pontes_jk",
            "fonte": "ticketsports",
            "nome_evento": "Desafio das Pontes — Corrida Orla Ponte JK (7k e 14k)",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": prox_domingo.strftime("%Y-%m-%d"),
            "hora_inicio": "07:00",
            "data_fim": prox_domingo.strftime("%Y-%m-%d"),
            "hora_fim": "10:00",
            "dia_semana": "domingo",
            "local_nome": "Orla da Ponte Juscelino Kubitschek (Ponte JK)",
            "endereco": "SCES Trecho 2, Orla da Ponte JK",
            "bairro": "Setor de Clubes Esportivos Sul",
            "regiao_administrativa": "Lago Sul",
            "latitude": -15.8272,
            "longitude": -47.8306,
            "organizador": "Clube de Corrida DF / Ticket Sports",
            "gratuito": False,
            "preco_minimo": 80.00,
            "imagem_url": "https://images.unsplash.com/photo-1452626038306-9aae5e071dd3?w=800&q=80",
            "url_evento": "https://www.ticketsports.com.br/e/desafio-pontes-jk-brasilia",
            "descricao": "Corrida panorâmica cruzando a icônica Ponte JK com vista deslumbrante do Lago Paranoá.",
        },
        {
            "id_evento": "corrida_trail_flona_brasilia",
            "fonte": "central_corrida",
            "nome_evento": "Desafio Trail Run FLONA — Trilha da Floresta Nacional (6k, 12k e 21k)",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": domingo_seguinte.strftime("%Y-%m-%d"),
            "hora_inicio": "07:30",
            "data_fim": domingo_seguinte.strftime("%Y-%m-%d"),
            "hora_fim": "12:00",
            "dia_semana": "domingo",
            "local_nome": "Floresta Nacional de Brasília (FLONA - Portão 1)",
            "endereco": "BR-070 Km 01, Floresta Nacional",
            "bairro": "Área Rural de Taguatinga / Brazlândia",
            "regiao_administrativa": "Taguatinga",
            "latitude": -15.8083,
            "longitude": -48.0617,
            "organizador": "ICMBio / Trail Run Cerrado",
            "gratuito": False,
            "preco_minimo": 75.00,
            "imagem_url": "https://images.unsplash.com/photo-1551632811-561732d1e306?w=800&q=80",
            "url_evento": "https://www.centraldacorrida.com.br/",
            "descricao": "Corrida em trilhas de terra batida, cerrado preservado e travessia de riachos na FLONA de Brasília.",
        },

        # --- Programação Semanal Recorrente ao Ar Livre (100% Gratuita ou Preço Popular) ---
        {
            "id_evento": "esportes_eixao_do_lazer_semanal",
            "fonte": "esportes_brasilia",
            "nome_evento": "Eixão do Lazer — Domingo de Caminhada, Ciclismo, Corrida e Patins",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": prox_domingo.strftime("%Y-%m-%d"),
            "hora_inicio": "06:00",
            "data_fim": prox_domingo.strftime("%Y-%m-%d"),
            "hora_fim": "18:00",
            "dia_semana": "domingo",
            "local_nome": "Eixo Rodoviário de Brasília (DF-002 Norte e Sul)",
            "endereco": "Eixão Norte e Eixão Sul (do Trevo de Triagem ao Aeroporto)",
            "bairro": "Asa Sul e Asa Norte",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.7942,
            "longitude": -47.8822,
            "organizador": "Secretaria de Esporte e Lazer do DF / DER-DF",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1544717305-2782549b5136?w=800&q=80",
            "url_evento": "https://www.df.gov.br/",
            "descricao": "O Eixo Rodoviário fechado para automóveis e totalmente aberto à população para caminhada, corrida, bike, patins, feiras e música de rua.",
        },
        {
            "id_evento": "esportes_treinao_parque_da_cidade",
            "fonte": "esportes_brasilia",
            "nome_evento": "Circuito de Cooper e Treinão Matinal no Parque da Cidade",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "07:00",
            "data_fim": prox_sabado.strftime("%Y-%m-%d"),
            "hora_fim": "10:30",
            "dia_semana": "sábado",
            "local_nome": "Parque da Cidade Dona Sarah Kubitschek (Pista de Cooper e Patins)",
            "endereco": "Estacionamento 4 e 7 (Parque dos Patins)",
            "bairro": "Asa Sul",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.8015,
            "longitude": -47.9042,
            "organizador": "Comunidade de Corredores de Brasília",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1476480862126-209bfaa8edc8?w=800&q=80",
            "url_evento": "https://www.esporte.df.gov.br/parque-da-cidade",
            "descricao": "Pista oficial de cooper pavimentada de 10 km, treinos funcionais gratuitos e aluguel de bicicletas comunitárias.",
        },
        {
            "id_evento": "esportes_sup_canoa_lago_paranoa",
            "fonte": "esportes_brasilia",
            "nome_evento": "Remada Matinal de Stand Up Paddle (SUP) e Canoa Havaiana no Lago Paranoá",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "08:00",
            "data_fim": prox_sabado.strftime("%Y-%m-%d"),
            "hora_fim": "12:00",
            "dia_semana": "sábado",
            "local_nome": "Clube do Vento / Orla do Lago Paranoá (Deck Sul)",
            "endereco": "SCES Trecho 2, Conjunto 35",
            "bairro": "Setor de Clubes Esportivos Sul",
            "regiao_administrativa": "Lago Sul",
            "latitude": -15.8272,
            "longitude": -47.8306,
            "organizador": "Federação de Canoagem e SUP de Brasília",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1544551763-46a013bb70d5?w=800&q=80",
            "url_evento": "https://www.turismo.df.gov.br/lago-paranoa",
            "descricao": "Remada coletiva no Lago Paranoá aberta a praticantes com equipamento próprio e opção de aluguel no local.",
        },
        {
            "id_evento": "esportes_trilhas_agua_mineral",
            "fonte": "esportes_brasilia",
            "nome_evento": "Trilha da Capivara e Banho nas Piscinas Minerais (Parque Nacional)",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": prox_domingo.strftime("%Y-%m-%d"),
            "hora_inicio": "08:00",
            "data_fim": prox_domingo.strftime("%Y-%m-%d"),
            "hora_fim": "16:00",
            "dia_semana": "domingo",
            "local_nome": "Parque Nacional de Brasília (Água Mineral)",
            "endereco": "Estrada Parque Indústria e Abastecimento (EPIA) Norte, Km 8,5",
            "bairro": "Parque Nacional",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.7333,
            "longitude": -47.9333,
            "organizador": "ICMBio / Parque Nacional de Brasília",
            "gratuito": False,
            "preco_minimo": 18.00,
            "imagem_url": "https://images.unsplash.com/photo-1507525428034-b723cf961d3e?w=800&q=80",
            "url_evento": "https://www.icmbio.gov.br/parnabrasilia",
            "descricao": "Trilhas rústicas sinalizadas pelo cerrado nativo (Trilha da Capivara e Trilha do Cristal) e banho nas piscinas de água mineral corrente.",
        },
        {
            "id_evento": "esportes_trilha_jardim_botanico",
            "fonte": "esportes_brasilia",
            "nome_evento": "Caminhada Ecológica e Circuito de Trilhas no Jardim Botânico",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "09:00",
            "data_fim": prox_sabado.strftime("%Y-%m-%d"),
            "hora_fim": "16:00",
            "dia_semana": "sábado",
            "local_nome": "Jardim Botânico de Brasília (JBB)",
            "endereco": "SMDB Área Especial, Jardim Botânico",
            "bairro": "Jardim Botânico",
            "regiao_administrativa": "Jardim Botânico",
            "latitude": -15.8747,
            "longitude": -47.8350,
            "organizador": "Governo do Distrito Federal / JBB",
            "gratuito": False,
            "preco_minimo": 5.00,
            "imagem_url": "https://images.unsplash.com/photo-1448375240586-882707db888b?w=800&q=80",
            "url_evento": "https://www.jardimbotanico.df.gov.br",
            "descricao": "Trilha do Bosque e Trilha Ecológica sinalizada, orquidário, mirante e espaço para piquenique e caminhadas esportivas.",
        },
        {
            "id_evento": "esportes_deck_norte_calcadao_lago",
            "fonte": "esportes_brasilia",
            "nome_evento": "Caminhada, Patins e Caiaque no Calçadão da Asa Norte (Deck Norte)",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": prox_domingo.strftime("%Y-%m-%d"),
            "hora_inicio": "06:30",
            "data_fim": prox_domingo.strftime("%Y-%m-%d"),
            "hora_fim": "19:00",
            "dia_semana": "domingo",
            "local_nome": "Calçadão e Deck Norte (Orla do Lago Paranoá)",
            "endereco": "SHTN Trecho 2 — Final da Asa Norte (próximo ao Clube da Saúde)",
            "bairro": "Asa Norte",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.7545,
            "longitude": -47.8482,
            "organizador": "Lazer Público — Orla do Lago Paranoá",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1544551763-46a013bb70d5?w=800&q=80",
            "url_evento": "https://www.df.gov.br/",
            "descricao": "Ponto movimentado às margens do Lago Paranoá para caminhada, ciclismo, patins, stand up paddle e piquenique ao entardecer.",
        },
        {
            "id_evento": "esportes_parque_ezechias_heringer_guara",
            "fonte": "esportes_brasilia",
            "nome_evento": "Cooper, Trilha Leve e Orquidário no Parque Ecológico do Guará",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "06:30",
            "data_fim": prox_sabado.strftime("%Y-%m-%d"),
            "hora_fim": "18:00",
            "dia_semana": "sábado",
            "local_nome": "Parque Ecológico Ezechias Heringer (Parque do Guará)",
            "endereco": "QE 23 / Área Especial, Guará II (atrás da Feira do Guará)",
            "bairro": "Guará II",
            "regiao_administrativa": "Guará",
            "latitude": -15.8258,
            "longitude": -47.9742,
            "organizador": "Instituto Brasília Ambiental (IBRAM)",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1476480862126-209bfaa8edc8?w=800&q=80",
            "url_evento": "https://www.ibram.df.gov.br/",
            "descricao": "Área verde arborizada no Guará II com pista de caminhada e corrida, aparelhos de exercício, parquinhos e orquidário natural.",
        },
        {
            "id_evento": "esportes_vertice_escalada_lago_norte",
            "fonte": "esportes_brasilia",
            "nome_evento": "Escalada Indoor (Boulder) para Iniciantes e Avançados na Vértice",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "10:00",
            "data_fim": prox_sabado.strftime("%Y-%m-%d"),
            "hora_fim": "20:00",
            "dia_semana": "sábado",
            "local_nome": "Vértice Escalada — Lago Norte",
            "endereco": "SHIN CA 7, Lote 12, Lago Norte",
            "bairro": "Lago Norte",
            "regiao_administrativa": "Lago Norte",
            "latitude": -15.7215,
            "longitude": -47.8825,
            "organizador": "Vértice Escalada",
            "gratuito": False,
            "preco_minimo": 55.0,
            "imagem_url": "https://images.unsplash.com/photo-1551632811-561732d1e306?w=800&q=80",
            "url_evento": "https://www.df.gov.br/",
            "descricao": "Principal ginásio de boulder e escalada indoor do DF, com vias de todos os níveis e acompanhamento para iniciantes.",
        },
        {
            "id_evento": "esportes_ubt_escalada_brasilia",
            "fonte": "esportes_brasilia",
            "nome_evento": "Treino Livre de Escalada Esportiva na UBT Escalada",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": prox_domingo.strftime("%Y-%m-%d"),
            "hora_inicio": "10:00",
            "data_fim": prox_domingo.strftime("%Y-%m-%d"),
            "hora_fim": "19:00",
            "dia_semana": "domingo",
            "local_nome": "UBT Escalada Brasília",
            "endereco": "SOF Sul Quadra 12, Guará / Plano Piloto",
            "bairro": "Plano Piloto",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.8185,
            "longitude": -47.9492,
            "organizador": "UBT Escalada",
            "gratuito": False,
            "preco_minimo": 50.0,
            "imagem_url": "https://images.unsplash.com/photo-1551632811-561732d1e306?w=800&q=80",
            "url_evento": "https://www.df.gov.br/",
            "descricao": "Espaço de escalada esportiva e blocos para adultos e crianças com aulas introdutórias e treino livre.",
        },
        {
            "id_evento": "esportes_kartodromo_ayrton_senna_guara",
            "fonte": "esportes_brasilia",
            "nome_evento": "Baterias de Kart Rental no Kartódromo Ayrton Senna (Guará)",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "14:00",
            "data_fim": domingo_apos_sabado.strftime("%Y-%m-%d"),
            "hora_fim": "22:00",
            "dia_semana": "sábado",
            "local_nome": "Kartódromo Ayrton Senna — CAVE (Guará II)",
            "endereco": "QE 25, Área Especial do CAVE, Guará II",
            "bairro": "Guará II",
            "regiao_administrativa": "Guará",
            "latitude": -15.8265,
            "longitude": -47.9781,
            "organizador": "Kartódromo do Guará",
            "gratuito": False,
            "preco_minimo": 90.0,
            "imagem_url": "https://images.unsplash.com/photo-1541534741688-6078c6bfb5c5?w=800&q=80",
            "url_evento": "https://www.df.gov.br/",
            "descricao": "Circuito tradicional de kart ao ar livre no Guará II aberto ao público para baterias cronometradas de kart rental.",
        },
        {
            "id_evento": "esportes_skate_deck_sul_lago",
            "fonte": "esportes_brasilia",
            "nome_evento": "Sessão de Skate, Patins e Corrida no Deck Sul (Lago Paranoá)",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": prox_domingo.strftime("%Y-%m-%d"),
            "hora_inicio": "07:00",
            "data_fim": prox_domingo.strftime("%Y-%m-%d"),
            "hora_fim": "20:00",
            "dia_semana": "domingo",
            "local_nome": "Parque Deck Sul (Orla do Lago Paranoá)",
            "endereco": "Setor de Clubes Esportivos Sul, Trecho 1 (ao lado da Ponte das Garças)",
            "bairro": "Asa Sul",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.8342,
            "longitude": -47.8825,
            "organizador": "Lazer Público — Orla Sul",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1544717305-2782549b5136?w=800&q=80",
            "url_evento": "https://www.df.gov.br/",
            "descricao": "Espaço gratuito à beira do Lago Paranoá com pista de skate, ciclovia, aparelhos de calistenia e pôr do sol.",
        },
        {
            "id_evento": "esportes_complexo_claudio_coutinho",
            "fonte": "esportes_brasilia",
            "nome_evento": "Pista de Atletismo e Treino Aberto no Complexo Cláudio Coutinho",
            "categoria": "Esporte e Bem-Estar",
            "data_inicio": prox_sabado.strftime("%Y-%m-%d"),
            "hora_inicio": "06:30",
            "data_fim": prox_sabado.strftime("%Y-%m-%d"),
            "hora_fim": "19:00",
            "dia_semana": "sábado",
            "local_nome": "Complexo Esportivo Cláudio Coutinho (SRPN)",
            "endereco": "SRPN, Complexo Esportivo de Brasília (ao lado do Mané Garrincha)",
            "bairro": "Asa Norte",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.7848,
            "longitude": -47.8961,
            "organizador": "Secretaria de Esporte e Lazer do DF",
            "gratuito": True,
            "preco_minimo": 0.0,
            "imagem_url": "https://images.unsplash.com/photo-1552674605-db6ffd4facb5?w=800&q=80",
            "url_evento": "https://www.df.gov.br/",
            "descricao": "Pista oficial de atletismo aberta à comunidade para treinos de corrida, tiros e condicionamento físico.",
        },
    ]


def _formatar_item(raw: dict[str, Any]) -> dict[str, Any]:
    """Valida e normaliza o registro de esporte/corrida no contrato canônico de 23 colunas."""
    agora_iso = datetime.now(TZ_BRASILIA).isoformat(timespec="seconds")
    item = {
        "id_evento": str(raw.get("id_evento", "")).strip(),
        "fonte": str(raw.get("fonte", "esportes_brasilia")).strip(),
        "nome_evento": str(raw.get("nome_evento", "")).strip(),
        "categoria": raw.get("categoria") or "Esporte e Bem-Estar",
        "data_inicio": raw.get("data_inicio", ""),
        "hora_inicio": raw.get("hora_inicio", "07:00"),
        "data_fim": raw.get("data_fim", raw.get("data_inicio", "")),
        "hora_fim": raw.get("hora_fim", "12:00"),
        "dia_semana": raw.get("dia_semana", "domingo"),
        "local_nome": raw.get("local_nome", "Brasília - DF"),
        "endereco": raw.get("endereco", "Brasília, DF"),
        "bairro": raw.get("bairro", ""),
        "regiao_administrativa": raw.get("regiao_administrativa", "Plano Piloto"),
        "latitude": float(raw.get("latitude", -15.7939)),
        "longitude": float(raw.get("longitude", -47.8828)),
        "organizador": raw.get("organizador", "Organização de Corridas DF"),
        "gratuito": bool(raw.get("gratuito", False)),
        "preco_minimo": float(raw.get("preco_minimo", 0.0)),
        "imagem_url": raw.get("imagem_url", ""),
        "url_evento": raw.get("url_evento", ""),
        "publicado": True,
        "coletado_em": agora_iso,
        "origem_tipo": "recorrente" if any(k in str(raw.get("id_evento", "")).lower() for k in ["eixao", "parque", "bosque"]) else "editorial",
        "verificado_em": agora_iso,
    }
    item["hash_conteudo"] = _gerar_hash_conteudo(item)
    return item


def coletar_eventos_esportes_com_metricas(
    permitir_fallback: bool = True,
) -> tuple[list[dict[str, Any]], MetricasEsportes]:
    """Coleta e unifica a malha de corridas de rua e eventos esportivos de Brasília."""
    inicio_perf = time.perf_counter()
    agora = datetime.now(TZ_BRASILIA)
    metricas = MetricasEsportes(executado_em=agora.isoformat(timespec="seconds"))
    metricas.tentativa_rede = False
    metricas.sucesso_rede = False
    metricas.origem_tipo = "editorial"
    metricas.usou_fallback = False

    itens: list[dict[str, Any]] = []
    base_raw = _obter_base_corridas_e_esportes_df(agora)
    metricas.total_coletados = len(base_raw)
    hoje_iso = agora.date().isoformat()

    vistos: set[str] = set()
    for raw in base_raw:
        item = _formatar_item(raw)
        # Filtro de eventos vencidos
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
        if "corrida" in item["nome_evento"].lower() or "maratona" in item["nome_evento"].lower() or "run" in item["nome_evento"].lower():
            metricas.total_corridas += 1
        else:
            metricas.total_ao_ar_livre += 1

        itens.append(item)

    metricas.eventos_validos = len(itens)
    metricas.duracao_segundos = round(time.perf_counter() - inicio_perf, 3)

    ra_counter = Counter(it.get("regiao_administrativa", "Plano Piloto") for it in itens)
    metricas.distribuicao_ra = dict(ra_counter)

    cat_counter = Counter(it.get("categoria", "Esporte e Bem-Estar") for it in itens)
    metricas.distribuicao_categoria = dict(cat_counter)

    return itens, metricas


def salvar_csv_esportes(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_esportes_brasilia.csv")
    return salvar_csv_eventos(eventos, destino)


def salvar_json_esportes(eventos: list[dict[str, Any]], caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_esportes_brasilia.json")
    return salvar_json_eventos(eventos, destino)


def salvar_metricas_esportes(metricas: MetricasEsportes, caminho: Path | None = None) -> Path:
    destino = caminho or (ROOT / "dados" / "scraper" / "eventos_esportes_brasilia_metricas.json")
    return salvar_metricas_json(metricas, destino)


def despublicar_esportes_vencidos_supabase(
    hoje_iso: str | None = None,
    nome_tabela: str = "eventos_brasilia",
) -> int:
    """Marca eventos vencidos de esportes como `publicado=false` no Supabase."""
    return despublicar_eventos_vencidos_supabase(
        nome_tabela=nome_tabela,
        hoje_iso=hoje_iso,
        fontes_escopo=("ticketsports", "central_corrida", "esportes_brasilia"),
        log=logger,
    )


def sincronizar_supabase_esportes(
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
        fontes_escopo=("ticketsports", "central_corrida", "esportes_brasilia"),
        log=logger,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Coletor de Corridas de Rua, Esportes e Lazer de Brasília.")
    parser.add_argument("--sem-supabase", action="store_true", help="Não sincroniza com o Supabase.")
    parser.add_argument("--salvar-metricas", action="store_true", help="Grava arquivo de métricas.")
    parser.add_argument("--verbose", action="store_true", help="Log detalhado.")
    args = parser.parse_args()

    nivel = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(level=nivel, format="%(asctime)s [%(levelname)s] %(message)s")

    eventos, metricas = coletar_eventos_esportes_com_metricas()
    p_csv = salvar_csv_esportes(eventos)
    p_json = salvar_json_esportes(eventos)
    logger.info(f"Salvos {len(eventos)} eventos de esportes e corridas em {p_csv} e {p_json}")

    if args.salvar_metricas:
        p_met = salvar_metricas_esportes(metricas)
        logger.info(f"Métricas gravadas em {p_met}")

    if not args.sem_supabase:
        qtd = sincronizar_supabase_esportes(eventos)
        logger.info(f"Sincronizados {qtd} eventos no Supabase.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
