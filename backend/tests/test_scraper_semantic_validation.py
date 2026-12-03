"""Testes de validação semântica profunda dos dados de eventos (BSBora).

Verifica regras semânticas essenciais (não apenas presença de colunas):
1. Ausência de eventos vencidos no catálogo consolidado.
2. Formato estrito ISO de datas e horários válidos.
3. Plausibilidade geográfica das coordenadas (Bounding Box do Distrito Federal e Entorno).
4. Coerência lógica de preços e gratuidade.
5. Validação dos tipos de procedência (origem_tipo) e timestamp de verificação.
6. Estrutura e formato de URLs de origem e imagem.
7. Regressão contra inferência arbitrária de horários falsos em parsers.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from dados.scraper.bilheteria_digital_eventos import parse_html_bilheteria_digital
from dados.scraper.coletar_todos_eventos import consolidar_eventos

TZ_BRASILIA = ZoneInfo("America/Sao_Paulo")

# Bounding box oficial do DF e Entorno imediato
LAT_MIN, LAT_MAX = -16.5, -15.3
LON_MIN, LON_MAX = -48.5, -47.1

ORIGENS_VALIDAS = {"live", "snapshot", "recorrente", "editorial"}


@pytest.fixture(scope="module")
def eventos_consolidados():
    """Gera um snapshot consolidado de todas as fontes com fallback offline ativado."""
    eventos, metricas = consolidar_eventos(
        paginas_sympla=1,
        permitir_fallback=True,
    )
    return eventos, metricas


def test_sem_eventos_vencidos_no_consolidado(eventos_consolidados):
    """Nenhum evento no consolidado pode ter data final anterior à data corrente."""
    eventos, metricas = eventos_consolidados
    hoje_iso = datetime.now(TZ_BRASILIA).date().isoformat()

    eventos_vencidos = []
    for ev in eventos:
        data_limite = ev.get("data_fim") or ev.get("data_inicio") or ""
        if data_limite and data_limite < hoje_iso:
            eventos_vencidos.append((ev.get("id_evento"), ev.get("nome_evento"), data_limite))

    assert not eventos_vencidos, f"Encontrados eventos vencidos no catálogo: {eventos_vencidos}"


def test_semantica_datas_e_horarios(eventos_consolidados):
    """Valida formato ISO-8601 de datas (YYYY-MM-DD) e horários (HH:MM ou HH:MM:SS)."""
    eventos, _ = eventos_consolidados
    padrao_data = re.compile(r"^\d{4}-\d{2}-\d{2}$")
    padrao_hora = re.compile(r"^\d{2}:\d{2}(:\d{2})?$")

    for ev in eventos:
        dt_ini = ev.get("data_inicio", "")
        assert padrao_data.match(dt_ini), f"data_inicio inválida em {ev.get('id_evento')}: '{dt_ini}'"

        # Tenta instanciar como data real
        ano, mes, dia = map(int, dt_ini.split("-"))
        data_real_ini = date(ano, mes, dia)
        assert data_real_ini.year >= 2026, f"Ano incoerente: {data_real_ini.year}"

        dt_fim = ev.get("data_fim", "")
        if dt_fim:
            assert padrao_data.match(dt_fim), f"data_fim inválida em {ev.get('id_evento')}: '{dt_fim}'"
            a_f, m_f, d_f = map(int, dt_fim.split("-"))
            data_real_fim = date(a_f, m_f, d_f)
            assert data_real_fim >= data_real_ini, (
                f"data_fim ({dt_fim}) anterior a data_inicio ({dt_ini}) no evento {ev.get('id_evento')}"
            )

        hr_ini = ev.get("hora_inicio", "")
        if hr_ini:
            assert padrao_hora.match(hr_ini), f"hora_inicio inválida: '{hr_ini}'"
            partes = list(map(int, hr_ini.split(":")))
            hh, mm = partes[0], partes[1]
            assert 0 <= hh <= 23 and 0 <= mm <= 59, f"Horário fora dos limites: {hr_ini}"

        hr_fim = ev.get("hora_fim", "")
        if hr_fim:
            assert padrao_hora.match(hr_fim), f"hora_fim inválida: '{hr_fim}'"
            partes = list(map(int, hr_fim.split(":")))
            hh, mm = partes[0], partes[1]
            assert 0 <= hh <= 23 and 0 <= mm <= 59, f"Horário fora dos limites: {hr_fim}"


def test_semantica_coordenadas_plausibilidade_df_e_entorno(eventos_consolidados):
    """Coordenadas preenchidas devem estar dentro do DF; ausência deve ser explícita (ambas None)."""
    eventos, _ = eventos_consolidados

    for ev in eventos:
        lat = ev.get("latitude")
        lon = ev.get("longitude")

        if lat is None and lon is None:
            continue

        assert isinstance(lat, (int, float)), f"Latitude não numérica em {ev.get('id_evento')}: {lat}"
        assert isinstance(lon, (int, float)), f"Longitude não numérica em {ev.get('id_evento')}: {lon}"

        assert LAT_MIN <= lat <= LAT_MAX, (
            f"Latitude fora do DF ({lat}) no evento {ev.get('id_evento')} ({ev.get('local_nome')})"
        )
        assert LON_MIN <= lon <= LON_MAX, (
            f"Longitude fora do DF ({lon}) no evento {ev.get('id_evento')} ({ev.get('local_nome')})"
        )


def test_semantica_precos_e_gratuidade(eventos_consolidados):
    """Coerência lógica entre a flag gratuito e o valor de preco_minimo."""
    eventos, _ = eventos_consolidados

    for ev in eventos:
        gratuito = ev.get("gratuito")
        preco = ev.get("preco_minimo")

        assert isinstance(gratuito, bool), f"'gratuito' deve ser bool em {ev.get('id_evento')}"
        assert preco is None or isinstance(preco, (int, float)), (
            f"'preco_minimo' deve ser float ou None em {ev.get('id_evento')}: {preco}"
        )

        if preco is not None:
            assert preco >= 0.0, f"Preço negativo ({preco}) no evento {ev.get('id_evento')}"
            if preco > 0.0:
                assert gratuito is False, f"Evento com preco_minimo {preco} marcado como gratuito em {ev.get('id_evento')}"

        if gratuito is True:
            assert preco in (0.0, None), f"Evento gratuito com preco_minimo > 0 em {ev.get('id_evento')}: {preco}"


def test_semantica_origem_tipo_e_verificacao(eventos_consolidados):
    """Garante que a procedência é classificada nas categorias auditáveis e contém timestamp de verificação."""
    eventos, _ = eventos_consolidados

    for ev in eventos:
        origem = ev.get("origem_tipo")
        assert origem in ORIGENS_VALIDAS, (
            f"origem_tipo inválida '{origem}' no evento {ev.get('id_evento')} (válidas: {ORIGENS_VALIDAS})"
        )

        verificado_em = ev.get("verificado_em")
        assert verificado_em, f"Campo 'verificado_em' ausente ou vazio no evento {ev.get('id_evento')}"
        # Deve ser parseável como ISO datetime
        try:
            datetime.fromisoformat(verificado_em)
        except ValueError:
            pytest.fail(f"'verificado_em' não é ISO válido no evento {ev.get('id_evento')}: {verificado_em}")


def test_semantica_urls_estrutura(eventos_consolidados):
    """Valida estrutura de URLs dos eventos e imagens."""
    eventos, _ = eventos_consolidados

    for ev in eventos:
        url_ev = ev.get("url_evento", "")
        assert url_ev.startswith(("http://", "https://")), (
            f"url_evento não é URL HTTP/HTTPS válida: '{url_ev}' em {ev.get('id_evento')}"
        )

        img_url = ev.get("imagem_url", "")
        if img_url:
            assert img_url.startswith(("http://", "https://")), (
                f"imagem_url não é URL HTTP/HTTPS válida: '{img_url}' em {ev.get('id_evento')}"
            )


def test_regressao_parser_bilheteria_digital_sem_horario_falso():
    """Garante que datas da Bilheteria Digital sem horário explícito não sofram inferência de 20:00 falso."""
    from dados.scraper.bilheteria_digital_eventos import _calcular_data_evento

    html_sem_horario = """
    <div class="col-xs-12 col-sm-6 col-md-3">
        <a href="/evento/show-sem-hora">
            <span class="titulo-evento-thumb">Concerto Teste</span>
            <span class="data-evento-thumb">28 de Novembro</span>
            <span class="local-evento-thumb">Centro de Convenções Ulysses Guimarães</span>
        </a>
    </div>
    """
    itens = parse_html_bilheteria_digital(html_sem_horario)
    assert len(itens) == 1
    raw = itens[0]
    assert raw["data_raw"] == "28 de Novembro"

    # Teste de normalização de data sem horário arbitrário
    dt_ini, hr_ini, dt_fim, hr_fim, dia_semana = _calcular_data_evento(raw["data_raw"], datetime(2026, 11, 24))
    assert dt_ini == "2026-11-28"
    assert hr_ini == ""
    assert hr_fim == ""
