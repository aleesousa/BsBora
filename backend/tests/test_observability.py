import json
import logging

from fastapi.testclient import TestClient
import httpx
import pytest

from backend import assistant
from backend.config import Settings
from backend.main import create_app
from backend.tests.test_assistant import BODY, TOUR, client_for, retrieval_payload


def events(caplog):
    return [json.loads(record.message) for record in caplog.records
            if record.name == "uvicorn.error" and record.message.startswith('{"event": "chat_response"')]


def clock(monkeypatch, *times):
    ticks = iter(times)
    monkeypatch.setattr(assistant, "perf_counter", lambda: next(ticks))


def test_resposta_mede_busca_e_modelo_e_correlaciona_com_log(monkeypatch, caplog):
    clock(monkeypatch, 1, 1.1, 1.35, 1.5)
    with caplog.at_level(logging.INFO, logger="uvicorn.error"), client_for() as client:
        response = client.post("/api/chat", json=BODY)
    assert response.status_code == 200
    metrics = response.json()["observability"]
    assert metrics["total_elapsed_ms"] == 500
    assert metrics["model_elapsed_ms"] == 250
    assert metrics["model_called"] is True
    assert len(metrics["request_id"]) == 32
    event, = events(caplog)
    assert all(event[key] == value for key, value in metrics.items())
    assert event["status_code"] == 200
    assert event["model"] == "qwen2.5:3b"
    assert "message" not in event and "history" not in event and "context" not in event
    assert BODY["message"] not in json.dumps(event)


@pytest.mark.parametrize("kwargs,body", [
    ({}, {**BODY, "message": "Olá"}),
    ({}, {**BODY, "message": "Que dia é hoje?"}),
    ({"tours": []}, BODY),
    ({"search_data": {**retrieval_payload([TOUR]), "matches": []}}, BODY),
])
def test_respostas_sem_llm_nao_contabilizam_inferencia(monkeypatch, caplog, kwargs, body):
    clock(monkeypatch, 1, 1.5)
    with caplog.at_level(logging.INFO, logger="uvicorn.error"), client_for(**kwargs) as client:
        response = client.post("/api/chat", json=body)
    assert response.status_code == 200
    metrics = response.json()["observability"]
    assert metrics["total_elapsed_ms"] == 500
    assert metrics["model_called"] is False
    assert metrics["model_elapsed_ms"] is None
    assert events(caplog)[0]["model"] is None


@pytest.mark.parametrize("kwargs,status", [
    ({"ollama_status": 500}, 503),
    ({"raw": {"done": False}}, 502),
    ({"draft": {"message": "Inválido", "itinerary": [{
        "codigo": "INVENTADO", "date": "2099-01-01", "period": "manha", "motivo": "Teste",
    }]}}, 502),
])
def test_falhas_do_modelo_tambem_registram_tempo(monkeypatch, caplog, kwargs, status):
    clock(monkeypatch, 1, 1.1, 1.35, 1.5)
    with caplog.at_level(logging.INFO, logger="uvicorn.error"), client_for(**kwargs) as client:
        response = client.post("/api/chat", json=BODY)
    assert response.status_code == status
    event, = events(caplog)
    assert event["status_code"] == status
    assert event["total_elapsed_ms"] == 500
    assert event["model_elapsed_ms"] == 250
    assert event["model_called"] is True


def test_timeout_do_modelo_registra_duracao_e_status(monkeypatch, caplog):
    def timeout(request):
        raise httpx.ReadTimeout("timeout", request=request)

    clock(monkeypatch, 1, 1.1, 121.1, 121.5)
    with caplog.at_level(logging.INFO, logger="uvicorn.error"), TestClient(create_app(
        Settings(catalog_source="demo"), httpx.MockTransport(timeout)
    )) as client:
        response = client.post("/api/chat", json={**BODY, "catalog_source": "demo"})
    assert response.status_code == 504
    event, = events(caplog)
    assert event["status_code"] == 504
    assert event["model_elapsed_ms"] == 120000
    assert event["total_elapsed_ms"] == 120500


def test_falha_na_busca_registra_tempo_sem_inferencia(monkeypatch, caplog):
    clock(monkeypatch, 1, 1.5)
    with caplog.at_level(logging.INFO, logger="uvicorn.error"), client_for(catalog_status=500) as client:
        response = client.post("/api/chat", json=BODY)
    assert response.status_code == 503
    event, = events(caplog)
    assert event["status_code"] == 503
    assert event["total_elapsed_ms"] == 500
    assert event["model_called"] is False
    assert event["model_elapsed_ms"] is None


def test_cada_mensagem_recebe_identificador_proprio():
    with client_for() as client:
        responses = [client.post("/api/chat", json={**BODY, "message": "Olá"}).json() for _ in range(2)]
    assert responses[0]["observability"]["request_id"] != responses[1]["observability"]["request_id"]


def test_log_registra_event_ranking_da_busca_sem_texto_do_usuario(monkeypatch, caplog):
    """#131: o monitor MLOps mede fallback a partir do campo event_ranking do log real."""
    original = assistant.search

    async def busca_em_fallback(*args, **kwargs):
        return (await original(*args, **kwargs)).model_copy(update={"event_ranking": "text_fallback"})

    monkeypatch.setattr(assistant, "search", busca_em_fallback)
    with caplog.at_level(logging.INFO, logger="uvicorn.error"), client_for() as client:
        response = client.post("/api/chat", json=BODY)
    assert response.status_code == 200
    event, = events(caplog)
    assert event["event_ranking"] == "text_fallback"
    assert BODY["message"] not in json.dumps(event)


def test_log_sem_busca_registra_event_ranking_nulo(monkeypatch, caplog):
    with caplog.at_level(logging.INFO, logger="uvicorn.error"), client_for() as client:
        response = client.post("/api/chat", json={**BODY, "message": "Olá"})
    assert response.status_code == 200
    assert events(caplog)[0]["event_ranking"] is None
