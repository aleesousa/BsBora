"""Testes unitários para o Coletor da Bilheteria Digital DF (dados/scraper/bilheteria_digital_eventos.py)."""

from __future__ import annotations

import json
from pathlib import Path

from dados.scraper.bilheteria_digital_eventos import (
    COLUNAS_EVENTOS,
    coletar_eventos_bilheteria_com_metricas,
    parse_html_bilheteria_digital,
    salvar_csv_bilheteria,
    salvar_json_bilheteria,
    salvar_metricas_bilheteria,
)

HTML_AMOSTRA = """
<div class="row">
    <div class="col-lg-3 col-md-4 col-sm-6">
        <a href="/show-nelson-faria-clube-do-choro">
            <figure><img src="https://s3.amazonaws.com/assets.bilheteriadigital/eventos/70686a.jpg"></figure>
            <ul class="info-evento-thumb">
                <li>
                    <p class="titulo-evento-thumb">Nelson Faria e Sandro Haick em Talking Standards</p>
                    <p class="data-evento-thumb">28 de Novembro</p>
                    <div class="local-box-evento">CLUBE DO CHORO BRASÍLIA</div>
                </li>
            </ul>
        </a>
    </div>
    <div class="col-lg-3 col-md-4 col-sm-6">
        <a href="/comedia-standup-ulysses">
            <figure><img src="https://s3.amazonaws.com/assets.bilheteriadigital/eventos/standup.jpg"></figure>
            <ul class="info-evento-thumb">
                <li>
                    <p class="titulo-evento-thumb">Stand-up Comedy Show no Ulysses</p>
                    <p class="data-evento-thumb">12 de Dezembro</p>
                    <div class="local-box-evento">CENTRO DE CONVENÇÕES ULYSSES</div>
                </li>
            </ul>
        </a>
    </div>
</div>
"""


def test_parsing_html_estatico_bilheteria():
    itens = parse_html_bilheteria_digital(HTML_AMOSTRA)
    assert len(itens) == 2
    assert itens[0]["titulo"] == "Nelson Faria e Sandro Haick em Talking Standards"
    assert itens[0]["local"] == "CLUBE DO CHORO BRASÍLIA"
    assert itens[0]["data_raw"] == "28 de Novembro"
    assert itens[0]["link"] == "/show-nelson-faria-clube-do-choro"
    assert "70686a.jpg" in itens[0]["img"]

    assert itens[1]["titulo"] == "Stand-up Comedy Show no Ulysses"
    assert itens[1]["local"] == "CENTRO DE CONVENÇÕES ULYSSES"


def test_coleta_bilheteria_metricas_contrato_canonico():
    eventos, metricas = coletar_eventos_bilheteria_com_metricas(permitir_fallback=True)
    assert len(eventos) >= 5
    assert metricas.eventos_validos == len(eventos)

    for ev in eventos:
        for col in COLUNAS_EVENTOS:
            assert col in ev, f"Coluna obrigatória '{col}' ausente no evento {ev.get('id_evento')}"
        assert ev["fonte"] == "bilheteria_digital"
        assert len(ev["hash_conteudo"]) == 64
        assert ev["publicado"] is True
        assert ev["url_evento"].startswith("http")


def test_bilheteria_georreferenciamento_e_ra_df():
    eventos, _ = coletar_eventos_bilheteria_com_metricas(permitir_fallback=True)
    ras_validas = {
        "Plano Piloto",
        "Águas Claras",
        "Taguatinga",
        "SIA",
        "Entorno DF",
    }

    for ev in eventos:
        ra = ev["regiao_administrativa"]
        assert ra in ras_validas, f"RA inesperada para DF: {ra}"
        lat = ev["latitude"]
        lon = ev["longitude"]
        assert -16.5 <= lat <= -15.4, f"Latitude fora do DF/Entorno: {lat}"
        assert -48.5 <= lon <= -47.2, f"Longitude fora do DF/Entorno: {lon}"


def test_salvar_csv_json_bilheteria_atomico(tmp_path: Path):
    eventos, metricas = coletar_eventos_bilheteria_com_metricas(permitir_fallback=True)
    csv_file = tmp_path / "teste_bilheteria.csv"
    json_file = tmp_path / "teste_bilheteria.json"
    met_file = tmp_path / "teste_bilheteria_metricas.json"

    salvar_csv_bilheteria(eventos, csv_file)
    salvar_json_bilheteria(eventos, json_file)
    salvar_metricas_bilheteria(metricas, met_file)

    assert csv_file.is_file()
    assert json_file.is_file()
    assert met_file.is_file()

    linhas = csv_file.read_text(encoding="utf-8-sig").splitlines()
    assert len(linhas) == len(eventos) + 1

    dados = json.loads(json_file.read_text(encoding="utf-8"))
    assert len(dados) == len(eventos)
    assert dados[0]["id_evento"] == eventos[0]["id_evento"]

