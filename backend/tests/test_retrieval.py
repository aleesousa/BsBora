import asyncio
import copy
from dataclasses import replace
import json

from fastapi.testclient import TestClient
import httpx
import pytest

from backend.contracts import SearchRequest
from backend.errors import AssistantError
from backend.main import create_app
from backend.retrieval import effective_query, parse_result, search
from backend.tests.test_assistant import BODY, SETTINGS, TOUR, client_for, retrieval_payload


def test_inspecao_http_mostra_evidencias_sem_chamar_qwen():
    captured = []
    with client_for(capture=captured) as client:
        response = client.post("/api/retrieve", json={"message": "Museu de arte"})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["status"] == "ok"
    assert result["matches"][0]["similarity"] == 0.9
    assert result["matches"][0]["metadata"]["fonte_url"] == TOUR["fonte_url"]
    assert SETTINGS.supabase_publishable_key not in response.text
    assert captured == []


def test_chat_usa_somente_as_evidencias_da_busca_e_nao_le_catalogo_inteiro():
    captured = []
    relevant = {**TOUR, "codigo": "REAL-002", "nome": "Outro museu"}
    payload = retrieval_payload([relevant])
    draft = {"message": "Posso informar esse museu.", "itinerary": []}
    with client_for(search_data=payload, capture=captured, draft=draft) as client:
        response = client.post("/api/chat", json=BODY)
    assert response.status_code == 200
    data = captured[0]["messages"][1]["content"]
    assert "REAL-002" in data
    assert "REAL-001" not in data
    assert '"similaridade": 0.9' in data


def test_sem_correspondencia_nao_chama_qwen_nem_confunde_com_catalogo_vazio():
    payload = retrieval_payload([TOUR])
    payload["matches"] = []
    captured = []
    with client_for(search_data=payload, capture=captured) as client:
        response = client.post("/api/chat", json=BODY)
        inspection = client.post("/api/retrieve", json={"message": "Receita de bolo"})
    assert response.status_code == 200
    assert "evidência suficiente" in response.json()["message"]
    assert inspection.json()["status"] == "no_match"
    assert response.json()["itinerary"] == []
    assert captured == []


def test_pedido_generico_com_similaridade_realista_chega_ao_chat():
    payload = retrieval_payload([TOUR])
    payload["matches"][0]["similarity"] = 0.3291
    captured = []
    with client_for(search_data=payload, capture=captured) as client:
        response = client.post("/api/chat", json={**BODY, "message": "Quero um passeio ao ar livre"})
    assert response.status_code == 200, response.text
    assert len(captured) == 1
    assert '"similaridade": 0.3291' in captured[0]["messages"][1]["content"]


@pytest.mark.parametrize("message,expected", [
    ("Quero gastar pouco", "passeios gratuitos ou baratos"),
    ("Quero natureza!", "parques e passeios ao ar livre"),
    ("Quero cultura", "passeios culturais"),
])
def test_atalhos_recebem_contexto_de_passeios_sem_herdar_outro_assunto(message, expected):
    request = SearchRequest(message=message, history=[{"role": "user", "content": "Onde fica a Catedral?"}])
    query = effective_query(request)
    assert query.startswith(message)
    assert expected in query
    assert "Catedral" not in query


def test_indice_incompleto_tem_erro_e_nao_usa_recuperacao_textual():
    payload = {"status": "index_not_ready", "published_count": 10, "indexed_count": 9, "matches": []}
    captured = []
    with client_for(search_data=payload, capture=captured) as client:
        response = client.post("/api/chat", json=BODY)
    assert response.status_code == 503
    assert "atualizada" in response.json()["detail"]
    assert captured == []


@pytest.mark.parametrize("field,value", [
    ("content_hash", "f" * 64), ("content", "Descrição adulterada"),
    ("embedding_model_digest", "b" * 64), ("embedding_input_hash", "f" * 64),
    ("catalog_table", "passeios_catalogo"), ("embedding_dimensions", 512),
    ("processing_version", "outra-versao"), ("embedding_input_version", "outra-versao"),
    ("similarity", 0.2), ("similarity", 1.1),
])
def test_evidencia_incompativel_e_rejeitada_antes_do_qwen(field, value):
    payload = retrieval_payload([TOUR])
    payload["matches"][0][field] = value
    captured = []
    with client_for(search_data=payload, capture=captured) as client:
        response = client.post("/api/chat", json=BODY)
    assert response.status_code == 502
    assert captured == []


@pytest.mark.parametrize("field,value", [("publicado", False), ("adequado_criancas", None),
                                         ("preco_maximo", None)])
def test_metadados_alterados_sem_atualizar_documento_sao_rejeitados(field, value):
    payload = retrieval_payload([TOUR])
    payload["matches"][0]["metadata"][field] = value
    with client_for(search_data=payload) as client:
        assert client.post("/api/chat", json=BODY).status_code == 502


@pytest.mark.parametrize("data", [[], {}, {"status": "ok", "published_count": True, "indexed_count": 1, "matches": []},
                                  {"status": "catalog_empty", "published_count": 1, "indexed_count": 1, "matches": []}])
def test_contrato_invalido_da_rpc_nao_vira_ausencia_de_evidencia(data):
    with pytest.raises(AssistantError) as error:
        parse_result(data, SearchRequest(message="Museu"), "Museu", SETTINGS, "a" * 64, 0.1)
    assert error.value.status == 502


def test_resultados_duplicados_desordenados_e_nao_finitos_sao_rejeitados():
    valid = retrieval_payload([TOUR, {**TOUR, "codigo": "REAL-002"}])
    variants = [copy.deepcopy(valid) for _ in range(3)]
    variants[0]["matches"][1] = variants[0]["matches"][0].copy()
    variants[1]["matches"] = list(reversed(variants[1]["matches"]))
    variants[2]["matches"][0]["similarity"] = float("nan")
    for payload in variants:
        with pytest.raises(AssistantError):
            parse_result(payload, SearchRequest(message="Museu"), "Museu", SETTINGS, "a" * 64, 0.1)


def test_novo_assunto_nao_herda_perguntas_antigas():
    request = SearchRequest(message="Quero visitar o Parque da Cidade", history=[
        {"role": "user", "content": "Onde fica a Catedral?"},
        {"role": "assistant", "content": "No Plano Piloto."},
    ])
    assert effective_query(request) == request.message


@pytest.mark.parametrize("message", ["E o endereço?", "Qual é o horário?", "Esse passeio é gratuito?", "Como chego lá?"])
def test_referencia_curta_usa_apenas_a_ultima_pergunta_do_usuario(message):
    request = SearchRequest(message=message, history=[
        {"role": "user", "content": "Quero um parque"},
        {"role": "user", "content": "Onde fica a Catedral?"},
        {"role": "assistant", "content": "Texto gerado que não deve entrar na consulta."},
    ])
    query = effective_query(request)
    assert query.startswith(f"Pergunta atual: {message}")
    assert "Onde fica a Catedral?" in query
    assert "Quero um parque" not in query
    assert "Texto gerado" not in query


def test_ollama_indisponivel_nao_chega_ao_banco_ou_chat():
    requests = []

    def handle(request):
        requests.append(request)
        raise httpx.ConnectError("offline")

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            with pytest.raises(AssistantError) as error:
                await search(SearchRequest(message="Museu"), SETTINGS, client)
            assert error.value.status == 503
    asyncio.run(run())
    assert len(requests) == 1
    assert requests[0].url.path == "/api/tags"


@pytest.mark.parametrize("remote", [False, True])
def test_configuracao_e_aplicada_ao_vetor_e_a_rpc_sem_chave_secreta(remote):
    captured = []
    settings = replace(SETTINGS, retrieval_match_count=2, retrieval_min_similarity=0.6)
    if remote:
        settings = replace(settings, embeddings_url="https://embeddings.example.test/",
                           embeddings_api_token="token-de-teste")

    def handle(request):
        captured.append(request)
        if request.url.path in {"/api/tags", "/api/embed"}:
            if remote:
                assert request.url.scheme == "https" and request.url.host == "embeddings.example.test"
                assert request.headers["authorization"] == "Bearer token-de-teste"
            else:
                assert request.url.scheme == "http" and request.url.host == "127.0.0.1"
                assert "authorization" not in request.headers
            assert "apikey" not in request.headers
        if request.url.path == "/api/tags":
            assert request.method == "GET"
            return httpx.Response(200, json={"models": [{"name": "embeddinggemma:300m", "digest": "a" * 64}]})
        if request.url.path == "/api/embed":
            assert request.method == "POST"
            payload = json.loads(request.content)
            assert payload["input"] == ["task: search result | query: Museu de arte"]
            assert payload["truncate"] is False
            return httpx.Response(200, json={"embeddings": [[1] + [0] * 767]})
        assert "authorization" not in request.headers
        assert request.headers["apikey"] == SETTINGS.supabase_publishable_key
        assert request.method == "POST" and request.url.path == "/rest/v1/rpc/buscar_passeios"
        payload = json.loads(request.content)
        assert payload["p_match_count"] == 2
        assert payload["p_min_similarity"] == 0.6
        assert payload["p_model_digest"] == "a" * 64
        assert len(payload["p_query_embedding"]) == 768
        return httpx.Response(200, json=retrieval_payload([TOUR]))

    with TestClient(create_app(settings, httpx.MockTransport(handle))) as client:
        assert client.post("/api/retrieve", json={"message": "Museu de arte"}).status_code == 200
    assert len(captured) == 4


@pytest.mark.parametrize("values", [{"retrieval_match_count": 0}, {"retrieval_match_count": 11},
                                   {"retrieval_min_similarity": float("nan")}, {"retrieval_min_similarity": 1.01}])
def test_parametros_invalidos_sao_recusados(values):
    with pytest.raises(ValueError, match="RETRIEVAL"):
        replace(SETTINGS, **values).validate()
