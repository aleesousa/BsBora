"""Testes unitários para o Coletor de Cinemas (dados/scraper/ingresso_cinemas.py)."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from unittest.mock import MagicMock

from dados.scraper.ingresso_cinemas import (
    COLUNAS,
    MetricasCinema,
    despublicar_sessoes_vencidas_supabase,
    enviar_supabase,
    extrair_sessoes,
    gerar_alertas_operacionais_cinema,
    salvar_csv,
    salvar_json,
    salvar_metricas,
)


def test_extrair_sessoes_filtra_datas_vencidas():
    cinema = {
        "name": "Cine Brasília",
        "address": "EQS 106/107",
        "number": "S/N",
        "addressComplement": "",
        "neighborhood": "Asa Sul",
    }
    dias = [
        {
            "date": "2026-11-23",
            "dayOfWeek": "segunda-feira",
            "movies": [
                {
                    "title": "Filme Passado",
                    "genres": ["Drama"],
                    "duration": "100",
                    "contentRating": "12 anos",
                    "rooms": [{"name": "Sala 1", "sessions": [{"time": "19:00", "price": 30.0}]}],
                }
            ],
        },
        {
            "date": "2026-11-28",
            "dayOfWeek": "sábado",
            "movies": [
                {
                    "title": "Filme Futuro",
                    "genres": ["Comédia"],
                    "duration": "95",
                    "contentRating": "Livre",
                    "rooms": [{"name": "Sala 1", "sessions": [{"time": "20:00", "price": 32.0, "type": ["2D", "Nacional"]}]}],
                }
            ],
        },
    ]

    sessoes = extrair_sessoes(cinema, dias, hoje_iso="2026-11-24")
    assert len(sessoes) == 1
    assert sessoes[0]["filme"] == "Filme Futuro"
    assert sessoes[0]["data"] == "2026-11-28"
    assert sessoes[0]["preco_inteira"] == 32.0
    assert sessoes[0]["preco_meia_estimado"] == 16.0
    assert sessoes[0]["publicado"] is True


def test_salvar_csv_json_e_metricas_atomico(tmp_path: Path):
    registros = [
        {
            "cinema_nome": "Cine Brasília",
            "cinema_endereco": "EQS 106/107, Asa Sul",
            "filme": "Ainda Estou Aqui",
            "genero": "Drama",
            "duracao_min": "135",
            "classificacao": "14 anos",
            "data": "2026-11-28",
            "dia_semana": "sábado",
            "horario": "19:00",
            "sala": "Sala 1",
            "tipo_sessao": "2D | Nacional",
            "preco_inteira": 30.0,
            "preco_meia_estimado": 15.0,
            "publicado": True,
            "coletado_em": "2026-11-24T12:00:00-03:00",
        }
    ]
    metricas = MetricasCinema(
        executado_em="2026-11-24T12:00:00-03:00",
        duracao_segundos=1.25,
        total_cinemas=10,
        total_cinemas_com_sessoes=10,
        total_filmes=1,
        total_sessoes=1,
    )

    csv_p = salvar_csv(registros, destino=tmp_path / "sessoes.csv")
    json_p = salvar_json(registros, destino=tmp_path / "sessoes.json")
    met_p = salvar_metricas(metricas, destino=tmp_path / "metricas.json")

    assert csv_p.is_file() and json_p.is_file() and met_p.is_file()
    assert list(tmp_path.glob("*.tmp")) == []

    with open(csv_p, "r", encoding="utf-8-sig") as f:
        header = next(csv.reader(f))
        assert header == COLUNAS

    assert json.loads(json_p.read_text(encoding="utf-8"))[0]["filme"] == "Ainda Estou Aqui"
    assert json.loads(met_p.read_text(encoding="utf-8"))["total_sessoes"] == 1


def test_despublicar_sessoes_vencidas_e_enviar_supabase_sem_delete(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://exemplo.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "srv-key")

    mock_client = MagicMock()
    mock_client.patch.return_value = MagicMock(status_code=200, text='[{"id": "1"}, {"id": "2"}]', json=lambda: [{"id": "1"}, {"id": "2"}])
    mock_client.post.return_value = MagicMock(status_code=201, text="", raise_for_status=lambda: None)
    mock_ctx = MagicMock()
    mock_ctx.__enter__.return_value = mock_client

    monkeypatch.setattr("dados.scraper.ingresso_cinemas.httpx.Client", lambda **kwargs: mock_ctx)

    registros = [
        {
            "cinema_nome": "Cine Brasília",
            "cinema_endereco": "EQS 106/107",
            "filme": "Ainda Estou Aqui",
            "genero": "Drama",
            "duracao_min": "135",
            "classificacao": "14 anos",
            "data": "2026-11-28",
            "dia_semana": "sábado",
            "horario": "19:00",
            "sala": "Sala 1",
            "tipo_sessao": "2D",
            "preco_inteira": 30.0,
            "preco_meia_estimado": 15.0,
            "publicado": True,
            "coletado_em": "2026-11-24T12:00:00-03:00",
        }
    ]
    total_sync, total_despub = enviar_supabase(registros)

    assert total_sync == 1
    assert total_despub == 2
    mock_client.delete.assert_not_called()
    mock_client.patch.assert_called_once()
    patch_url, patch_kwargs = mock_client.patch.call_args[0][0], mock_client.patch.call_args[1]
    assert "publicado=eq.true&data=lt." in patch_url
    assert patch_kwargs["json"] == {"publicado": False}

    # Testando chamada isolada de despublicar_sessoes_vencidas_supabase
    total_dir = despublicar_sessoes_vencidas_supabase(hoje_iso="2026-11-24", client=mock_client)
    assert total_dir == 2


def test_gerar_alertas_operacionais_cinema():
    m = MetricasCinema(
        total_cinemas=10,
        total_cinemas_com_sessoes=8,
        total_sessoes=120,
        total_sem_preco=5,
        usou_fallback_drivein=True,
    )
    alertas = gerar_alertas_operacionais_cinema(m)
    texto = "\n".join(alertas)
    assert "2 cinema(s)" in texto
    assert "Cine Drive-in" in texto
    assert "5 sessões de cinema sem `preco_inteira`" in texto
