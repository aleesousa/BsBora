import copy
from dataclasses import replace
from datetime import timedelta
import json

from fastapi.testclient import TestClient
import httpx
import pytest

from backend.config import Settings
from backend.contracts import Tour, today_local
from backend.embedding_profile import INPUT_VERSION, document_input
from backend.search_documents import build_document
import hashlib
from backend.main import create_app

DAY = today_local() + timedelta(days=1)
SETTINGS = Settings(supabase_url="https://example.supabase.co", supabase_publishable_key="sb_publishable_test",
                    auto_index_enabled=False)
TOUR = {
    "codigo": "REAL-001", "nome": "Passeio da equipe", "descricao": "Museu de arte.",
    "categoria": "cultura", "regiao_administrativa": "Plano Piloto", "publicado": True,
    "preco_minimo": 10, "preco_maximo": 15, "adequado_criancas": True,
    "fonte_url": "https://example.org/fonte", "verificado_em": "2026-11-03",
}
STEP = {"codigo": "REAL-001", "date": DAY.isoformat(), "period": "manha", "motivo": "Combina com seu interesse por cultura."}
BODY = {
    "message": "Quero um roteiro cultural", "catalog_source": "supabase", "history": [],
    "context": {"month": DAY.strftime("%Y-%m"), "participants": 2, "available_centavos": 5000,
                "origin": "Plano Piloto", "interests": ["cultura"], "children": False,
                "free_dates": [DAY.isoformat()], "occupied_slots": []},
}


def retrieval_payload(tours):
    published = [Tour.model_validate(row) for row in tours if row.get("publicado")]
    matches = []
    for i, tour in enumerate(published[:SETTINGS.retrieval_match_count]):
        document = build_document(tour, SETTINGS)
        matches.append({**document.model_dump(exclude={"catalog_source"}), "similarity": 0.9 - i * 0.05,
                        "embedding_model": "embeddinggemma:300m", "embedding_model_digest": "a" * 64,
                        "embedding_dimensions": 768, "embedding_input_version": INPUT_VERSION,
                        "embedding_input_hash": hashlib.sha256(document_input(document).encode()).hexdigest()})
    return {"status": "ok" if published else "catalog_empty", "published_count": len(published),
            "indexed_count": len(published), "matches": matches}


def client_for(tours=None, draft=None, ollama_status=200, catalog_status=200, capture=None, raw=None, search_data=None,
               settings=None, deepseek=None):
    settings = SETTINGS if settings is None else settings

    def handle(request):
        if request.url.host == "api.deepseek.com":
            assert deepseek is not None
            return deepseek(request)
        if settings.chat_provider == "deepseek":
            assert "authorization" not in request.headers
            assert request.url.path != "/api/chat"
        if request.url.host == "example.supabase.co":
            assert request.method == "POST"
            assert request.url.path == "/rest/v1/rpc/buscar_passeios"
            assert request.headers["apikey"] == "sb_publishable_test"
            assert "authorization" not in request.headers
            return httpx.Response(catalog_status, json=search_data if search_data is not None else
                                  retrieval_payload([TOUR] if tours is None else tours))
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "embeddinggemma:300m", "digest": "a" * 64}]})
        if request.url.path == "/api/embed":
            assert "apikey" not in request.headers
            return httpx.Response(200, json={"embeddings": [[1.0] + [0.0] * 767]})
        assert request.url == "http://127.0.0.1:11434/api/chat"
        payload = json.loads(request.content)
        assert payload["model"] == "qwen2.5:3b"
        assert payload["stream"] is False
        assert payload["think"] is False
        assert payload["format"]["type"] == "object"
        assert "apikey" not in request.headers
        if capture is not None:
            capture.append(payload)
        content = json.dumps(draft or {"message": "Bora conhecer o DF?", "itinerary": [STEP]})
        return httpx.Response(ollama_status, json=raw if raw is not None else {
            "done": True, "done_reason": "stop", "message": {"content": content},
        })
    return TestClient(create_app(settings, httpx.MockTransport(handle)))


def test_roteiro_enriquecido_com_dados_do_banco_e_total_deterministico():
    with client_for() as client:
        response = client.post("/api/chat", json=BODY)
    assert response.status_code == 200, response.text
    data = response.json()
    step = data["itinerary"][0]
    assert step["nome"] == TOUR["nome"]
    assert step["fonte_url"] == TOUR["fonte_url"]
    assert step["entrada_grupo_centavos"] == 3000
    assert data["total_entradas_centavos"] == 3000
    assert "Transporte" in " ".join(data["warnings"])


@pytest.mark.parametrize("message", ["Monte um roteiro cultural", "Planeje meu fim de semana", "Marque para amanhã"])
def test_chat_informativo_encaminha_planejamento_sem_chamar_modelo(message):
    with client_for(tours=[]) as client:
        response = client.post("/api/chat", json={**BODY, "information_only": True, "agent_planning": True,
                                                 "message": message})
    assert response.status_code == 200, response.text
    data = response.json()
    assert "Planejar com custos" in data["message"]
    assert data["itinerary"] == []
    assert data["schedule_requested"] is False
    assert data["required_context_month"] is None
    assert data["observability"]["model_called"] is False


@pytest.mark.parametrize("message", ["Quero fazer um passeio cultural", "Quais passeios culturais você indica amanhã?"])
def test_chat_informativo_preserva_indicacoes_e_descarta_roteiro_do_modelo(message):
    capture = []
    with client_for(capture=capture, draft={"message": "Seu roteiro está pronto", "itinerary": [STEP]}) as client:
        response = client.post("/api/chat", json={**BODY, "information_only": True, "message": message})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["itinerary"] == []
    assert data["place_references"][0]["codigo"] == TOUR["codigo"]
    assert data["place_references"][0]["fonte_url"] == TOUR["fonte_url"]
    assert "roteiro" not in data["message"]
    assert capture[0]["format"]["properties"]["itinerary"] == {"const": []}
    assert "codigos_permitidos_no_roteiro" not in capture[0]["messages"][1]["content"]


@pytest.mark.parametrize("step,change", [
    ({**STEP, "codigo": "INVENTADO"}, {}),
    ({**STEP, "date": (DAY + timedelta(days=1)).isoformat()}, {}),
    (STEP, {"occupied_slots": [{"date": DAY.isoformat(), "period": "manha"}]}),
    (STEP, {"available_centavos": 2999}),
])
def test_rejeita_roteiro_inventado_data_indisponivel_conflito_e_saldo(step, change):
    body = copy.deepcopy(BODY)
    body["context"].update(change)
    with client_for(draft={"message": "Roteiro", "itinerary": [step]}) as client:
        response = client.post("/api/chat", json=body)
    assert response.status_code == 502
    assert "itinerary" not in response.json()


def test_soma_entradas_de_todas_as_etapas_e_rejeita_repeticoes():
    second = {**TOUR, "codigo": "REAL-002"}
    steps = [STEP, {**STEP, "codigo": "REAL-002", "period": "tarde"}]
    with client_for(tours=[TOUR, second], draft={"message": "Roteiro", "itinerary": steps}) as client:
        assert client.post("/api/chat", json=BODY).status_code == 502
    with client_for(draft={"message": "Roteiro", "itinerary": [STEP, {**STEP, "period": "tarde"}]}) as client:
        assert client.post("/api/chat", json=BODY).status_code == 502


def test_preco_desconhecido_nao_vira_gratis():
    with client_for(tours=[{**TOUR, "preco_maximo": None}]) as client:
        assert client.post("/api/chat", json=BODY).status_code == 502


@pytest.mark.parametrize("child_suitability", [None, False])
def test_criancas_nao_bloqueiam_conversa_sobre_catalogo_sem_confirmacao(child_suitability):
    body = copy.deepcopy(BODY)
    body["message"] = "O que é esse museu?"
    body["context"]["children"] = True
    captured = []
    draft = {"message": "É um museu de arte cadastrado no Plano Piloto. A adequação infantil não está confirmada.", "itinerary": []}
    with client_for(tours=[{**TOUR, "adequado_criancas": child_suitability}], draft=draft, capture=captured) as client:
        response = client.post("/api/chat", json=body)
    assert response.status_code == 200
    assert response.json()["message"] == draft["message"]
    assert response.json()["itinerary"] == []
    assert len(captured) == 1
    context = json.loads(captured[0]["messages"][1]["content"])["contexto"]
    assert context["codigos_permitidos_no_roteiro"] == []
    assert context["catalogo"][0]["codigo"] == "REAL-001"
    assert "infantil" in " ".join(response.json()["warnings"])


@pytest.mark.parametrize("child_suitability", [None, False])
def test_roteiro_com_criancas_ainda_rejeita_passeios_sem_confirmacao(child_suitability):
    body = copy.deepcopy(BODY)
    body["context"]["children"] = True
    with client_for(tours=[{**TOUR, "adequado_criancas": child_suitability}]) as client:
        assert client.post("/api/chat", json=body).status_code == 502


def test_perguntas_distintas_chegam_ao_modelo_com_mesmo_catalogo_sem_confirmacao_infantil():
    body = copy.deepcopy(BODY)
    body["context"]["children"] = True
    capture = []
    draft = {"message": "Posso consultar os dados desse local no catálogo.", "itinerary": []}
    with client_for(tours=[{**TOUR, "adequado_criancas": None}], draft=draft, capture=capture) as client:
        for message in ("O que é esse museu?", "Qual é o endereço?"):
            assert client.post("/api/chat", json={**body, "message": message}).status_code == 200
    assert [payload["messages"][-1]["content"] for payload in capture] == ["O que é esse museu?", "Qual é o endereço?"]


def test_vazio_e_rascunhos_nao_recebem_fallback_ficticio():
    for tours in ([], [{**TOUR, "publicado": False}]):
        captured = []
        with client_for(tours=tours, capture=captured) as client:
            response = client.post("/api/chat", json=BODY)
        assert response.status_code == 200
        assert response.json()["itinerary"] == []
        assert captured == []


def test_historico_chega_ao_modelo_sem_permitir_papel_system():
    body = copy.deepcopy(BODY)
    body["history"] = [{"role": "user", "content": "Prefiro museus"}, {"role": "assistant", "content": "Qual dia?"}]
    capture = []
    with client_for(capture=capture) as client:
        assert client.post("/api/chat", json=body).status_code == 200
        body["history"][0]["role"] = "system"
        assert client.post("/api/chat", json=body).status_code == 422
    assert json.loads(capture[0]["messages"][1]["content"])["historico"][0]["content"] == "Prefiro museus"


def test_contexto_do_modelo_e_limitado_mas_resposta_preserva_dados_completos():
    capture = []
    body = copy.deepcopy(BODY)
    body["history"] = [{"role": "user", "content": f"Mensagem {i}: " + "x" * 3000} for i in range(12)]
    tour = {**TOUR, "horarios": "Consultar regras de visitação. " * 30}
    with client_for(tours=[tour], capture=capture) as client:
        response = client.post("/api/chat", json=body)
    assert response.status_code == 200
    messages = capture[0]["messages"]
    assert [message["role"] for message in messages] == ["system", "user", "user"]
    data = json.loads(messages[1]["content"])
    assert len(data["historico"]) == 6
    assert all(len(message["content"]) <= 1500 for message in data["historico"])
    assert data["historico"][0]["content"].startswith("Mensagem 6:")
    assert "[texto abreviado]" in data["contexto"]["catalogo"][0]["horarios"]
    assert response.json()["itinerary"][0]["horarios"] == tour["horarios"].strip()


@pytest.mark.parametrize("change", [
    {"participants": 0}, {"available_centavos": -1}, {"participants": 1.5},
    {"free_dates": ["2020-01-01"]}, {"free_dates": ["2099-01-01"]},
])
def test_contexto_invalido_nao_chega_aos_servicos(change):
    body = copy.deepcopy(BODY)
    body["context"].update(change)
    with client_for() as client:
        assert client.post("/api/chat", json=body).status_code == 422


def test_catalogo_diferente_bloqueia_a_conversa():
    for changes in ({"catalog_source": "demo"}, {"catalog_table": "passeios_catalogo"}):
        with client_for() as client:
            assert client.post("/api/chat", json={**BODY, **changes}).status_code == 409


@pytest.mark.parametrize("api_tables,site_tables", [
    ((), ["passeios", "sessoes_cinema"]),
    (("passeios", "sessoes_cinema"), ["passeios"]),
    (("passeios", "sessoes_cinema"), ["passeios", "sessoes_cinema", "sessoes_cinema"]),
])
def test_divergencia_de_tabelas_mostra_configuracoes_e_correcao(api_tables, site_tables):
    settings = replace(SETTINGS, catalog_tables=api_tables)
    def unexpected(request):
        pytest.fail("Divergência deve ser detectada antes de consultar serviços.")

    with TestClient(create_app(settings, httpx.MockTransport(unexpected))) as client:
        response = client.post("/api/chat", json={**BODY, "catalog_tables": site_tables})
    assert response.status_code == 409
    detail = response.json()["detail"]
    assert f"Tabelas do site: {', '.join(site_tables)}." in detail
    assert f"Tabelas da API: {', '.join(settings.enabled_tables)}." in detail
    assert "SUPABASE_CATALOG_TABLES em backend/.env" in detail
    assert "reinicie a API" in detail
    assert "git pull não atualiza" in detail
    assert settings.supabase_publishable_key not in detail


def test_divergencia_de_modo_mostra_fontes_e_correcao():
    with client_for() as client:
        response = client.post("/api/chat", json={**BODY, "catalog_source": "demo"})
    assert response.status_code == 409
    detail = response.json()["detail"]
    assert "O site usa demo; a API usa supabase." in detail
    assert "CATALOG_SOURCE em backend/.env" in detail


@pytest.mark.parametrize("site_tables", [
    ["passeios", "sessoes_cinema"],
    ["sessoes_cinema", "passeios"],
])
def test_chat_aceita_mesmas_tabelas_em_qualquer_ordem(site_tables):
    settings = replace(SETTINGS, catalog_tables=("passeios", "sessoes_cinema"))
    def unexpected(request):
        pytest.fail("Saudação não deve consultar serviços.")

    with TestClient(create_app(settings, httpx.MockTransport(unexpected))) as client:
        response = client.post("/api/chat", json={**BODY, "message": "Oi", "catalog_tables": site_tables})
    assert response.status_code == 200, response.text


@pytest.mark.parametrize("message", ["Oi", "Olá!", "Bom dia", "Boa tarde!", "Boa noite."])
def test_saudacao_inicia_conversa_sem_exigir_evidencia_do_catalogo(message):
    def unexpected(request):
        pytest.fail(f"Saudação não deve consultar serviços: {request.url.path}")
    with TestClient(create_app(SETTINGS, httpx.MockTransport(unexpected))) as client:
        response = client.post("/api/chat", json={**BODY, "message": message})
        mismatch = client.post("/api/chat", json={**BODY, "message": message, "catalog_source": "demo"})
    assert response.status_code == 200
    assert "Distrito Federal" in response.json()["message"]
    assert response.json()["itinerary"] == []
    assert mismatch.status_code == 409


def test_saudacao_com_pedido_de_passeio_continua_consultando_evidencias():
    captured = []
    with client_for(capture=captured) as client:
        response = client.post("/api/chat", json={**BODY, "message": "Olá, quero um roteiro cultural"})
    assert response.status_code == 200
    assert len(captured) == 1


@pytest.mark.parametrize("status", [401, 404, 500])
def test_falha_supabase_nao_chama_llm(status):
    capture = []
    with client_for(catalog_status=status, capture=capture) as client:
        assert client.post("/api/chat", json=BODY).status_code == 503
    assert capture == []


def test_modelo_ausente_e_json_invalido_tem_erro_util():
    with client_for(ollama_status=404) as client:
        assert client.post("/api/chat", json=BODY).status_code == 503
    for raw in ({"done": True, "message": {"content": "não é JSON"}},
                {"done": False}, [], {"done": True, "done_reason": "length"}):
        with client_for(raw=raw) as client:
            assert client.post("/api/chat", json=BODY).status_code == 502
    with client_for(draft={"message": "x" * 4001, "itinerary": []}) as client:
        assert client.post("/api/chat", json=BODY).status_code == 502


def test_ollama_timeout_e_conexao_recusada():
    for error, status in ((httpx.ReadTimeout("timeout"), 504), (httpx.ConnectError("offline"), 503)):
        def handle(request):
            if request.url.host == "example.supabase.co":
                return httpx.Response(200, json=retrieval_payload([TOUR]))
            if request.url.path == "/api/tags":
                return httpx.Response(200, json={"models": [{"name": "embeddinggemma:300m", "digest": "a" * 64}]})
            if request.url.path == "/api/embed":
                return httpx.Response(200, json={"embeddings": [[1.0] + [0.0] * 767]})
            raise error
        with TestClient(create_app(SETTINGS, httpx.MockTransport(handle))) as client:
            assert client.post("/api/chat", json=BODY).status_code == status


def test_health_nao_expoe_chave_e_estatico_nao_expoe_env():
    with client_for() as client:
        health = client.get("/api/health")
        assert health.json()["provider"] == "ollama"
        assert SETTINGS.supabase_publishable_key not in health.text
        assert client.get("/").status_code == 200
        assert client.get("/backend/.env").status_code == 404


def test_chat_deepseek_reutiliza_busca_e_validacao_e_registra_tokens(caplog):
    settings = replace(SETTINGS, chat_provider="deepseek", deepseek_api_key="chave-simulada")
    usage = {"prompt_tokens": 300, "prompt_cache_hit_tokens": 100,
             "prompt_cache_miss_tokens": 200, "completion_tokens": 40}

    def respond(request):
        assert request.url == "https://api.deepseek.com/chat/completions"
        assert request.headers["authorization"] == "Bearer chave-simulada"
        payload = json.loads(request.content)
        assert payload["model"] == "deepseek-flash"
        assert payload["stream"] is False
        assert payload["thinking"] == {"type": "disabled"}
        assert payload["response_format"] == {"type": "json_object"}
        assert payload["max_tokens"] == 2048
        assert [message["role"] for message in payload["messages"]] == ["system", "user", "user"]
        context = json.loads(payload["messages"][1]["content"])["contexto"]
        assert context["codigos_permitidos_no_roteiro"] == [TOUR["codigo"]]
        content = json.dumps({"message": "Bora conhecer o DF?", "itinerary": [STEP]})
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": content}}],
                                         "usage": {**usage, "unexpected": "chave-simulada"}})

    caplog.set_level("INFO", logger="uvicorn.error")
    with client_for(settings=settings, deepseek=respond) as client:
        health = client.get("/api/health")
        assert health.json()["provider"] == "deepseek"
        assert health.json()["model"] == "deepseek-flash"
        assert health.json()["embedding_model"] == "embeddinggemma:300m"
        assert "chave-simulada" not in health.text
        response = client.post("/api/chat", json=BODY)
    assert response.status_code == 200, response.text
    assert response.json()["itinerary"][0]["entrada_grupo_centavos"] == 3000
    event = next(json.loads(line) for line in caplog.messages if line.startswith('{"event": "chat_response"'))
    assert event["provider"] == "deepseek"
    assert event["model"] == "deepseek-flash"
    assert event["usage"] == usage
    assert "chave-simulada" not in caplog.text


@pytest.mark.parametrize("status,finish_reason,content,expected,detail", [
    (402, None, None, 503, "sem saldo"),
    (401, None, None, 503, "credenciais"),
    (200, "length", "{}", 502, "resposta inválida"),
    (200, "stop", "   ", 502, "resposta inválida"),
])
def test_chat_deepseek_trata_erros_do_provedor(status, finish_reason, content, expected, detail):
    settings = replace(SETTINGS, chat_provider="deepseek", deepseek_api_key="chave-simulada")

    def respond(_request):
        return httpx.Response(status, json={"choices": [{"finish_reason": finish_reason,
                                                        "message": {"content": content}}]})

    with client_for(settings=settings, deepseek=respond) as client:
        response = client.post("/api/chat", json=BODY)
    assert response.status_code == expected
    assert detail in response.json()["detail"]


@pytest.mark.parametrize("path", ["/", "/config.mjs", "/app.mjs", "/styles.css"])
def test_site_revalida_arquivos_para_nao_reutilizar_catalogo_antigo(path):
    with client_for() as client:
        response = client.get(path)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-cache"
        cached = client.get(path, headers={"If-None-Match": response.headers["etag"]})
        assert cached.status_code == 304
        assert cached.headers["cache-control"] == "no-cache"


def test_modo_demo_e_explicito_e_identificado():
    def handle(request):
        assert request.url.host == "127.0.0.1"
        return httpx.Response(200, json={"done": True, "message": {"content": json.dumps({
            "message": "O catálogo é fictício. Qual passeio você prefere?", "itinerary": [],
        })}})
    settings = Settings(catalog_source="demo")
    with TestClient(create_app(settings, httpx.MockTransport(handle))) as client:
        response = client.post("/api/chat", json={**BODY, "catalog_source": "demo"})
    assert response.status_code == 200
    assert response.json()["catalog_source"] == "demo"
    assert "fictícios" in response.json()["warnings"][0]


def test_datas_do_modelo_aparecem_sem_roteiro_e_fora_dos_dias_livres():
    draft = {"message": "Veja as datas no calendário.", "itinerary": [],
             "calendar_dates": ["2026-12-25", "2026-12-24", "2026-12-25"]}
    with client_for(draft=draft) as client:
        response = client.post("/api/chat", json={**BODY, "message": "Mostre as datas mencionadas"})
    assert response.status_code == 200
    assert response.json()["calendar_dates"] == ["2026-12-24", "2026-12-25"]
    assert response.json()["itinerary"] == []


def test_pergunta_sobre_passeio_em_data_especifica_continua_consultando_catalogo():
    capture = []
    draft = {"message": "Posso consultar opções para essa data.", "itinerary": []}
    with client_for(draft=draft, capture=capture) as client:
        response = client.post("/api/chat", json={**BODY, "message": "Quero um passeio em 14/11/2026"})
    assert response.status_code == 200
    assert len(capture) == 1
    assert response.json()["calendar_dates"] == ["2026-11-14"]


def test_sem_dia_livre_mostra_locais_e_pede_para_marcar_em_vez_de_502():
    # Achado da regressão da Semana 7 (#79): com o perfil sem dia livre no mês, o modelo inventava
    # uma data, a validação recusava e o site mostrava "roteiro incompatível" (502).
    body = copy.deepcopy(BODY)
    body["context"]["free_dates"] = []
    with client_for(draft={"message": "Sugestão de passeio.", "itinerary": [STEP]}) as client:
        response = client.post("/api/chat", json=body)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["itinerary"] == [] and data["total_entradas_centavos"] == 0
    assert [ref["codigo"] for ref in data["place_references"]] == [TOUR["codigo"]]
    assert any("Marque um dia livre em Meu mês" in aviso for aviso in data["warnings"])
