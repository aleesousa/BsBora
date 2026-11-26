"""Testes unitários para o Scraper de Agendas Culturais Locais do DF (JSON-LD e RSS)."""

from __future__ import annotations

from dados.scraper import agenda_cultural_df_eventos
from dados.scraper._common import COLUNAS_EVENTOS


def test_extrair_json_ld_eventos():
    html_sample = """
    <html><head>
      <script type="application/ld+json">
      {
        "@context": "https://schema.org",
        "@type": "MusicEvent",
        "name": "Festival de Jazz no Eixão",
        "startDate": "2026-12-05T17:00:00-03:00",
        "location": {
          "@type": "Place",
          "name": "Eixão Norte 208",
          "address": {"streetAddress": "SQN 208", "addressLocality": "Brasília"}
        },
        "offers": {"@type": "Offer", "price": "0"}
      }
      </script>
    </head></html>
    """
    evs = agenda_cultural_df_eventos.extrair_json_ld_eventos(html_sample, fonte_url="https://brasilia.deboa.com/")
    assert len(evs) == 1
    assert evs[0]["nome_evento"] == "Festival de Jazz no Eixão"
    assert evs[0]["data_inicio"] == "2026-12-05"
    assert evs[0]["gratuito"] is True


def test_extrair_rss_agenda_df():
    rss_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel>
      <item>
        <title>Feira Cultural Gratuita em Ceilândia neste sábado</title>
        <link>https://brasilia.deboa.com/feira-ceilandia</link>
        <description>Programação gratuita com música e teatro.</description>
        <pubDate>Thu, 26 Nov 2026 10:00:00 -0300</pubDate>
      </item>
      <item>
        <title>Previsão do tempo na cidade</title>
        <link>https://brasilia.deboa.com/clima</link>
        <description>Sol entre nuvens.</description>
      </item>
    </channel></rss>
    """
    evs = agenda_cultural_df_eventos.extrair_rss_agenda_df(rss_xml)
    assert len(evs) == 1
    assert "Ceilândia" in evs[0]["nome_evento"]
    assert evs[0]["gratuito"] is True


def test_coletar_agenda_df_live_mockado_e_fallback(monkeypatch):
    monkeypatch.setattr(
        agenda_cultural_df_eventos,
        "buscar_portais_agenda_df",
        lambda: [{"nome_evento": "Show de Samba no Plano Piloto", "url_evento": "https://brasilia.deboa.com/samba", "gratuito": True}],
    )
    evs, met = agenda_cultural_df_eventos.coletar_eventos_agenda_df_com_metricas()
    assert len(evs) >= 1
    assert any(e["nome_evento"] == "Show de Samba no Plano Piloto" for e in evs)
    assert met.sucesso_rede is True
    for col in COLUNAS_EVENTOS:
        assert col in evs[0]
    assert evs[0]["id_evento"].startswith("AGDF-")

    monkeypatch.setattr(agenda_cultural_df_eventos, "buscar_portais_agenda_df", lambda: [])
    evs_fb, met_fb = agenda_cultural_df_eventos.coletar_eventos_agenda_df_com_metricas(permitir_fallback=True)
    assert len(evs_fb) >= 4
    assert met_fb.usou_fallback is True
