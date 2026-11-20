import copy
from datetime import timedelta

from backend.tests.test_assistant import BODY, DAY, STEP, TOUR, client_for
from backend.contracts import ChatRequest, today_local
from backend.planning import asks_to_schedule, scheduling_intent
from backend.retrieval import effective_query
from backend.contracts import SearchRequest
import pytest


def scheduling_body(message=None):
    body = copy.deepcopy(BODY)
    body["message"] = message or f"Marque Passeio da equipe no dia {DAY.isoformat()} de manhã"
    body["context"]["free_dates"] = []
    return body


@pytest.mark.parametrize("message", ["Marque esse passeio amanhã", "Pode agendar no dia 14?", "Adicione à minha agenda", "Coloque no dia 14", "Quero incluir o passeio"])
def test_pedido_explicito_autoriza_agendamento(message):
    assert asks_to_schedule(message)


@pytest.mark.parametrize("message", ["Qual o endereço?", "Como faço para marcar?", "Não marque esse passeio", "Não quero que você marque", "Antes de marcar, qual é o preço?", "Quando eu pedir para marcar, o que acontece?", "Minha agenda está vazia", "Quero um roteiro cultural"])
def test_informacao_negacao_e_sugestao_nao_autorizam_agendamento(message):
    assert not asks_to_schedule(message)


def test_pedido_com_data_libera_dia_sem_marcacao_manual_e_gera_etapas():
    capture = []
    with client_for(capture=capture) as client:
        response = client.post("/api/chat", json={**scheduling_body(), "agent_planning": True})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["schedule_requested"] is True
    assert data["observability"]["planejador_elapsed_ms"] is None
    assert data["itinerary"][0]["date"] == DAY.isoformat()
    assert data["itinerary"][0]["period"] == "manha"
    assert '"agendamento_solicitado": true' in capture[0]["messages"][1]["content"]
    assert "nenhum passeio foi adicionado" not in " ".join(data["warnings"])


def test_conclui_roteiro_quando_modelo_so_pede_para_abrir_calendario():
    with client_for(draft={"message": "Abra a agenda e marque esse dia.", "itinerary": []}) as client:
        response = client.post("/api/chat", json=scheduling_body())
    data = response.json()
    assert response.status_code == 200, response.text
    assert data["schedule_requested"] is True
    assert len(data["itinerary"]) == 1
    assert data["itinerary"][0]["codigo"] == TOUR["codigo"]
    assert data["total_entradas_centavos"] == 3000
    assert "Abra a agenda" not in data["message"]


def test_data_fora_do_mes_pede_contexto_correto_antes_de_buscar_ou_chamar_modelo():
    target = (DAY.replace(day=28) + timedelta(days=5)).replace(day=14)
    capture = []
    with client_for(capture=capture) as client:
        response = client.post("/api/chat", json=scheduling_body(f"Marque no dia {target.isoformat()}"))
    assert response.status_code == 200
    assert response.json()["required_context_month"] == target.strftime("%Y-%m")
    assert response.json()["itinerary"] == []
    assert capture == []


def test_sem_data_pergunta_no_chat_e_resposta_com_data_completa_o_pedido():
    body = scheduling_body("Marque esse passeio")
    capture = []
    with client_for(capture=capture) as client:
        response = client.post("/api/chat", json=body)
        assert response.json()["schedule_requested"] is True
        assert response.json()["itinerary"] == []
        assert capture == []
        body["history"] = [{"role": "user", "content": body["message"]},
                           {"role": "assistant", "content": response.json()["message"]}]
        body["message"] = f"Dia {DAY.day} de manhã"
        response = client.post("/api/chat", json=body)
    assert response.status_code == 200, response.text
    assert response.json()["schedule_requested"] is True
    assert response.json()["itinerary"][0]["date"] == DAY.isoformat()


def test_confirmacao_sem_data_aproveita_data_explicita_anterior():
    body = scheduling_body("Pode marcar")
    body["history"] = [{"role": "user", "content": f"Gostei do museu para {DAY.isoformat()}"}]
    intent = scheduling_intent(ChatRequest.model_validate(body), today_local())
    assert intent.requested
    assert intent.dates == (DAY,)


@pytest.mark.parametrize("change,tours", [
    ({"available_centavos": 2999}, [TOUR]),
    ({"children": True}, [{**TOUR, "adequado_criancas": None}]),
    ({}, [{**TOUR, "preco_maximo": None}]),
    ({"occupied_slots": [{"date": DAY.isoformat(), "period": "manha"}]}, [TOUR]),
])
def test_fallback_respeita_saldo_criancas_precos_e_periodo(change, tours):
    body = scheduling_body()
    body["context"].update(change)
    with client_for(tours=tours, draft={"message": "Marque manualmente", "itinerary": []}) as client:
        response = client.post("/api/chat", json=body)
    assert response.status_code == 200
    assert response.json()["itinerary"] == []
    assert "Não encontrei uma opção" in response.json()["message"]


@pytest.mark.parametrize("step", [{**STEP, "date": (DAY + timedelta(days=1)).isoformat()}, {**STEP, "period": "tarde"}])
def test_modelo_nao_pode_trocar_data_ou_periodo_solicitado(step):
    body = scheduling_body()
    body["context"]["free_dates"] = [(DAY + timedelta(days=1)).isoformat()] if (DAY + timedelta(days=1)).month == DAY.month else []
    with client_for(draft={"message": "Pronto", "itinerary": [step]}) as client:
        assert client.post("/api/chat", json=body).status_code == 502


@pytest.mark.parametrize("message", [f"Não marque no dia {DAY.isoformat()}", f"Qual dia cai {DAY.isoformat()}?", "Quero um roteiro cultural"])
def test_consultas_e_sugestoes_nao_sinalizam_inclusao_na_agenda(message):
    with client_for(draft={"message": "Informação", "itinerary": []}) as client:
        response = client.post("/api/chat", json=scheduling_body(message))
    assert response.status_code == 200
    assert response.json()["schedule_requested"] is False


def test_data_passada_nao_gera_roteiro():
    with client_for() as client:
        response = client.post("/api/chat", json=scheduling_body("Marque para ontem"))
    assert response.status_code == 200
    assert response.json()["itinerary"] == []
    assert "hoje em diante" in response.json()["message"]


@pytest.mark.parametrize("message", ["Pode marcar para dia 14", "Dia 14 de manhã"])
def test_busca_preserva_local_no_pedido_de_agendamento_e_resposta_de_data(message):
    request = SearchRequest(message=message, history=[{"role": "user", "content": "Quero marcar o Museu Nacional"}])
    assert "Museu Nacional" in effective_query(request)


def test_fallback_nao_substitui_local_pedido_por_outro_mais_barato():
    other = {**TOUR, "codigo": "OUTRO", "nome": "Outro museu", "preco_maximo": 0, "preco_minimo": 0}
    body = scheduling_body(); body["context"]["available_centavos"] = 1000
    with client_for(tours=[TOUR, other], draft={"message": "Vá no outro museu", "itinerary": []}) as client:
        response = client.post("/api/chat", json=body)
    assert response.status_code == 200
    assert response.json()["itinerary"] == []
