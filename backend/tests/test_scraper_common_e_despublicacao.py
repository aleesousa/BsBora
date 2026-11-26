"""Testes unitários para o módulo compartilhado `_common.py` e despublicação lógica nos 4 coletores."""

from __future__ import annotations

import pytest

from dados.scraper import _common
from dados.scraper.ecoturismo_natureza_eventos import (
    coletar_eventos_ecoturismo_natureza,
    sincronizar_supabase_ecoturismo,
)
from dados.scraper.espacos_culturais_eventos import sincronizar_supabase_culturais
from dados.scraper.esportes_corridas_eventos import sincronizar_supabase_esportes
from dados.scraper.gastronomia_feiras_eventos import sincronizar_supabase_gastronomia


class _DummyResponse:
    def __init__(self, status_code: int, payload=None):
        self.status_code = status_code
        self._payload = payload if payload is not None else []
        self.text = "ok"

    def json(self):
        return self._payload


class _DummyClient:
    def __init__(self, calls: list[tuple[str, str, object]]):
        self.calls = calls

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def post(self, url, json=None, headers=None):
        self.calls.append(("POST", url, json))
        return _DummyResponse(201, [])

    def patch(self, url, json=None, headers=None):
        self.calls.append(("PATCH", url, json))
        return _DummyResponse(200, [{"id_evento": "expirado-1"}])


def test_sincronizar_ecoturismo_faz_upsert_e_despublica_vencidos_sem_delete(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://exemplo.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "chave-teste")

    chamadas: list[tuple[str, str, object]] = []
    monkeypatch.setattr(_common.httpx, "Client", lambda timeout=15.0: _DummyClient(chamadas))

    eventos = coletar_eventos_ecoturismo_natureza(limite=2)
    qtd = sincronizar_supabase_ecoturismo(eventos)

    assert qtd == 2
    metodos = [m for m, _, _ in chamadas]
    assert metodos == ["POST", "PATCH"]
    assert "DELETE" not in metodos

    _, patch_url, patch_body = chamadas[1]
    assert "publicado=eq.true" in patch_url
    assert "fonte=in.(ecoturismo_natureza)" in patch_url
    assert patch_body == {"publicado": False}


@pytest.mark.parametrize(
    "sync_fn,fonte_esperada",
    [
        (sincronizar_supabase_gastronomia, "gastronomia_feiras_brasilia"),
        (sincronizar_supabase_esportes, "ticketsports,central_corrida,esportes_brasilia"),
        (
            sincronizar_supabase_culturais,
            "caixa_cultural,renato_russo,cine_brasilia,shotgun_cena_indie,espacos_culturais",
        ),
    ],
)
def test_coletores_despublicam_vencidos_no_escopo_proprio(monkeypatch, sync_fn, fonte_esperada):
    monkeypatch.setenv("SUPABASE_URL", "https://exemplo.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "chave-teste")

    chamadas: list[tuple[str, str, object]] = []
    monkeypatch.setattr(_common.httpx, "Client", lambda timeout=15.0: _DummyClient(chamadas))

    eventos = [
        {
            "id_evento": "ev-1",
            "fonte": fonte_esperada.split(",")[0],
            "nome_evento": "Evento Teste",
            "categoria": "Teste",
            "data_inicio": "2026-11-28",
            "hora_inicio": "10:00",
            "data_fim": "2026-11-28",
            "hora_fim": "12:00",
            "dia_semana": "sábado",
            "local_nome": "Local Teste",
            "regiao_administrativa": "Plano Piloto",
            "latitude": -15.79,
            "longitude": -47.88,
            "gratuito": True,
            "preco_minimo": 0.0,
            "url_evento": "https://exemplo.com",
            "publicado": True,
            "hash_conteudo": "abc",
            "coletado_em": "2026-11-26T09:00:00-03:00",
        }
    ]
    qtd = sync_fn(eventos)

    assert qtd == 1
    assert [m for m, _, _ in chamadas] == ["POST", "PATCH"]
    assert f"fonte=in.({fonte_esperada})" in chamadas[1][1]
    assert chamadas[1][2] == {"publicado": False}

