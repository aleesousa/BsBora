from datetime import date
from types import SimpleNamespace

from fastapi.testclient import TestClient
import httpx
import pytest

from backend.calendar_queries import calendar_dates, is_calendar_only
from backend.config import Settings
from backend.main import create_app

TODAY = date(2026, 11, 5)
CONTEXT = SimpleNamespace(month="2026-11", free_dates=[date(2026, 11, 14), date(2026, 11, 21)])


@pytest.mark.parametrize("message,expected", [
    ("Que dia cai 14/11?", ["2026-11-14"]),
    ("Mostre 2026-12-25", ["2026-12-25"]),
    ("E 14 de novembro?", ["2026-11-14"]),
    ("sábado, 14 de novembro de 2026", ["2026-11-14"]),
    ("Quero ver o dia 14", ["2026-11-14"]),
    ("Marque no dia 14 de manhã", ["2026-11-14"]),
    ("E amanhã?", ["2026-11-06"]),
    ("Depois de amanhã", ["2026-11-07"]),
    ("Hoje e amanhã", ["2026-11-05", "2026-11-06"]),
    ("Quais são meus dias livres?", ["2026-11-14", "2026-11-21"]),
    ("Quais os sábados de novembro?", ["2026-11-07", "2026-11-14", "2026-11-21", "2026-11-28"]),
    ("Próximo sábado", ["2026-11-07"]),
    ("Sábado e domingo", ["2026-11-07", "2026-11-08"]),
    ("Fim de semana", ["2026-11-07", "2026-11-08"]),
    ("29/02/2028", ["2028-02-29"]),
    ("Quero natureza", []),
    ("Gastar 50 reais", []),
])
def test_resolve_datas_consultadas(message, expected):
    assert [d.isoformat() for d in calendar_dates(message, CONTEXT, TODAY)] == expected


def test_datas_invalidas_nao_sao_convertidas_em_outro_dia():
    assert calendar_dates("31/02/2026", CONTEXT, TODAY) == []
    assert calendar_dates("29/02/2027", CONTEXT, TODAY) == []
    assert calendar_dates("31 de fevereiro de 2026", CONTEXT, TODAY) == []


def test_mes_inteiro_e_proxima_semana():
    dates = calendar_dates("Mostre novembro no calendário", CONTEXT, TODAY)
    assert dates[0] == date(2026, 11, 1)
    assert dates[-1] == date(2026, 11, 30)
    assert len(dates) == 30
    assert calendar_dates("Próxima semana", CONTEXT, TODAY) == [date(2026, 11, d) for d in range(9, 16)]


def test_consulta_com_nome_de_local_nao_e_reduzida_a_calendario():
    assert is_calendar_only("Qual dia cai 14/11?")
    assert is_calendar_only("Quais são meus dias livres?")
    assert not is_calendar_only("Posso ir ao SESI em 14/11?")
    assert not is_calendar_only("Tem cinema em 14/11?")


def test_pergunta_de_data_retorna_calendario_sem_consultar_catalogo_ou_llm():
    def unexpected(request):
        pytest.fail(f"Consulta de data não deve depender de serviços: {request.url}")

    settings = Settings(catalog_source="demo", auto_index_enabled=False)
    body = {"message": "Qual dia da semana é 14/11/2026?", "catalog_source": "demo",
            "context": {"month": "2026-11", "participants": 2, "available_centavos": 5000,
                        "origin": "Plano Piloto", "free_dates": [], "occupied_slots": []}}
    with TestClient(create_app(settings, httpx.MockTransport(unexpected))) as client:
        response = client.post("/api/chat", json=body)
    assert response.status_code == 200
    assert response.json()["calendar_dates"] == ["2026-11-14"]
    assert response.json()["itinerary"] == []
    assert response.json()["total_entradas_centavos"] == 0
