"""Testes unitários para o Coletor de Grandes Shows (Ticketmaster API + Eventbrite/Shotgun)."""

from __future__ import annotations

from dados.scraper import grandes_shows_eventos
from dados.scraper._common import COLUNAS_EVENTOS


def test_parsear_resposta_ticketmaster():
    payload = {
        "_embedded": {
            "events": [
                {
                    "id": "TM12345",
                    "name": "Turnê Nacional na Arena BRB",
                    "url": "https://www.ticketmaster.com.br/event/tm12345",
                    "dates": {"start": {"localDate": "2026-12-12", "localTime": "21:00:00"}},
                    "priceRanges": [{"min": 120.0, "max": 450.0}],
                    "_embedded": {
                        "venues": [
                            {
                                "name": "Arena BRB Mané Garrincha",
                                "address": {"line1": "SRPN Trecho 1"},
                                "location": {"latitude": "-15.7836", "longitude": "-47.8992"},
                            }
                        ]
                    },
                }
            ]
        }
    }
    evs = grandes_shows_eventos.parsear_resposta_ticketmaster(payload)
    assert len(evs) == 1
    assert evs[0]["slug"] == "tm-TM12345"
    assert evs[0]["preco_minimo"] == 120.0
    assert evs[0]["hora_inicio"] == "21:00"


def test_coletar_grandes_shows_com_ticketmaster_e_fallback(monkeypatch):
    monkeypatch.setenv("TICKETMASTER_API_KEY", "fake-tm-key")
    monkeypatch.setattr(
        grandes_shows_eventos,
        "consultar_ticketmaster_api",
        lambda key: [
            {
                "slug": "tm-show-1",
                "nome_evento": "Show Teste Arena BRB",
                "data_inicio": "2026-12-10",
                "hora_inicio": "20:00",
                "local_nome": "Arena BRB",
                "preco_minimo": 100.0,
            }
        ],
    )
    monkeypatch.setattr(grandes_shows_eventos, "consultar_eventbrite_e_shotgun", lambda: [])

    evs, met = grandes_shows_eventos.coletar_eventos_grandes_shows_com_metricas()
    assert met.usou_ticketmaster_api is True
    assert met.sucesso_rede is True
    assert any(e["id_evento"] == "SHOW-tm-show-1" for e in evs)
    for col in COLUNAS_EVENTOS:
        assert col in evs[0]

    # Fallback quando tudo falha
    monkeypatch.delenv("TICKETMASTER_API_KEY", raising=False)
    evs_fb, met_fb = grandes_shows_eventos.coletar_eventos_grandes_shows_com_metricas(permitir_fallback=True)
    assert met_fb.usou_fallback is True
    assert len(evs_fb) >= 5
