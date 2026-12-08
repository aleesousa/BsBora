import asyncio
from dataclasses import replace
import json

import httpx
import pytest

from backend.config import Settings
from backend.embedding_profile import model_digest
from backend.embeddings import EmbeddingError, embed_texts, main


SETTINGS = Settings(ollama_embedding_dimensions=2, ollama_embedding_timeout_seconds=30)
TEXTS = ["Passeio ao ar livre em Brasília.", "Visita a um museu de arte."]


def generate(handler, texts=TEXTS, settings=SETTINGS):
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await embed_texts(texts, settings, client)
    return asyncio.run(run())


def test_embeddings_usam_modelo_proprio_lote_sem_truncamento_e_preservam_ordem():
    vectors = [[0.6, 0.8], [0.8, -0.6]]

    def handle(request):
        assert request.url == "http://127.0.0.1:11434/api/embed"
        assert json.loads(request.content) == {
            "model": "embeddinggemma:300m", "input": TEXTS, "truncate": False,
        }
        assert request.extensions["timeout"]["read"] == 30
        return httpx.Response(200, json={"embeddings": vectors})

    assert generate(handle) == vectors


@pytest.mark.parametrize("status,detail", [(404, "ollama pull"), (400, "truncamento"), (500, "HTTP 500")])
def test_erros_do_ollama_sao_explicitos_sem_vetores_ficticios(status, detail):
    with pytest.raises(EmbeddingError, match=detail):
        generate(lambda request: httpx.Response(status, json={"error": "erro"}))


@pytest.mark.parametrize("error,detail", [
    (httpx.ConnectError("recusado"), "execução"),
    (httpx.ReadTimeout("demorado"), "tempo"),
])
def test_indisponibilidade_e_timeout(error, detail):
    def handle(request):
        raise error
    with pytest.raises(EmbeddingError, match=detail):
        generate(handle)


@pytest.mark.parametrize("payload", [
    [], {}, {"embeddings": []}, {"embeddings": [[1, 0]]},
    {"embeddings": [[1, 0, 0], [1, 0, 0]]},
    {"embeddings": [[True, 0], [1, 0]]},
    {"embeddings": [["1", 0], [1, 0]]},
    {"embeddings": [[0, 0], [1, 0]]},
])
def test_rejeita_resposta_incompativel_com_indice(payload):
    with pytest.raises(EmbeddingError):
        generate(lambda request: httpx.Response(200, json=payload))


@pytest.mark.parametrize("content", ["não é JSON", '{"embeddings": [[NaN, 0], [1, 0]]}',
                                     '{"embeddings": [[Infinity, 0], [1, 0]]}'])
def test_rejeita_json_invalido_e_numeros_nao_finitos(content):
    with pytest.raises(EmbeddingError):
        generate(lambda request: httpx.Response(200, text=content))


@pytest.mark.parametrize("texts", [[], [""], ["  "], [None], "texto"])
def test_entrada_invalida_nao_chama_ollama(texts):
    def handle(request):
        pytest.fail("Não deve chamar o Ollama com entrada inválida")
    with pytest.raises(ValueError):
        generate(handle, texts=texts)


@pytest.mark.parametrize("change", [
    {"ollama_embedding_model": " "}, {"ollama_embedding_dimensions": 0},
    {"ollama_embedding_timeout_seconds": 0}, {"ollama_embedding_timeout_seconds": 601},
])
def test_configuracao_de_embeddings_invalida(change):
    with pytest.raises(ValueError, match="OLLAMA_EMBEDDING"):
        replace(SETTINGS, **change).validate()


def test_configuracao_de_embeddings_independente_do_chat(monkeypatch):
    monkeypatch.setattr("backend.config.load_dotenv", lambda path: None)
    monkeypatch.setenv("OLLAMA_MODEL", "qwen3:8b")
    monkeypatch.setenv("OLLAMA_EMBEDDING_MODEL", "outro-modelo:tag")
    monkeypatch.setenv("OLLAMA_EMBEDDING_DIMENSIONS", "512")
    monkeypatch.setenv("OLLAMA_EMBEDDING_TIMEOUT_SECONDS", "45")
    settings = Settings.from_env()
    assert settings.ollama_model == "qwen3:8b"
    assert settings.ollama_embedding_model == "outro-modelo:tag"
    assert settings.ollama_embedding_dimensions == 512
    assert settings.ollama_embedding_timeout_seconds == 45


def test_configuracao_da_vps_vem_do_ambiente_sem_expor_token(monkeypatch):
    monkeypatch.setattr("backend.config.load_dotenv", lambda path: None)
    monkeypatch.setenv("OLLAMA_URL", "http://localhost:11434")
    monkeypatch.setenv("EMBEDDINGS_URL", "https://embeddings.example.test/")
    monkeypatch.setenv("EMBEDDINGS_API_TOKEN", "token-de-teste")

    settings = Settings.from_env()

    assert settings.ollama_url == "http://localhost:11434"
    assert settings.embeddings_base_url == "https://embeddings.example.test"
    assert settings.embeddings_headers == {"Authorization": "Bearer token-de-teste"}
    assert "token-de-teste" not in repr(settings)


@pytest.mark.parametrize("url", [
    "http://embeddings.example.test", "https:///", "https://user:pass@embeddings.example.test",
    "https://embeddings.example.test/api", "https://embeddings.example.test?x=1",
    "https://embeddings.example.test/#fragmento", "https://embeddings.example.test:65536",
])
def test_configuracao_recusa_origem_invalida_da_vps(url):
    with pytest.raises(ValueError, match="EMBEDDINGS_URL"):
        replace(SETTINGS, embeddings_url=url, embeddings_api_token="token-de-teste").validate()


@pytest.mark.parametrize("token", ["", "Bearer token", "token\r\nX-Test: x"])
def test_configuracao_recusa_token_ausente_ou_invalido_na_vps(token):
    with pytest.raises(ValueError, match="EMBEDDINGS_API_TOKEN"):
        replace(SETTINGS, embeddings_url="https://embeddings.example.test", embeddings_api_token=token).validate()


def test_configuracao_recusa_token_sem_vps_e_ollama_remoto_no_chat():
    with pytest.raises(ValueError, match="EMBEDDINGS_URL"):
        replace(SETTINGS, embeddings_api_token="token-de-teste").validate()
    with pytest.raises(ValueError, match="OLLAMA_URL"):
        replace(SETTINGS, ollama_url="https://embeddings.example.test").validate()


@pytest.mark.parametrize("route", ["/api/embed", "/api/tags"])
def test_embeddings_remotos_nao_seguem_redirecionamento(route):
    settings = replace(SETTINGS, embeddings_url="https://embeddings.example.test", embeddings_api_token="token-de-teste")

    def handle(request):
        assert request.url == f"https://embeddings.example.test{route}"
        return httpx.Response(307, headers={"Location": "https://embeddings.example.test/outra-rota"})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle), follow_redirects=True) as client:
            with pytest.raises(EmbeddingError, match="HTTP 307"):
                if route == "/api/embed":
                    await embed_texts(TEXTS, settings, client)
                else:
                    await model_digest(settings, client)

    asyncio.run(run())


def test_comando_falha_com_codigo_de_saida_e_mensagem_util(monkeypatch, capsys):
    async def fail():
        raise EmbeddingError("Ollama indisponível")
    monkeypatch.setattr("backend.embeddings.check_embeddings", fail)
    assert main() == 1
    assert "Ollama indisponível" in capsys.readouterr().err
