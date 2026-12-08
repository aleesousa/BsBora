import asyncio
from dataclasses import replace
import json

import httpx
import pytest

from backend.config import Settings
from backend.index_catalog import (
    IndexingError, INPUT_VERSION, load_index, main, prepare_artifacts, prepare_index, query_input, save_index,
)


SETTINGS = Settings(supabase_url="https://example.supabase.co", supabase_publishable_key="sb_publishable_test")
SECRET = "sb_secret_test_server_only"
ROW = {"codigo": "BSB-001", "nome": "Museu d'Arte", "descricao": "Exposição em Brasília.",
       "categoria": "cultura", "regiao_administrativa": "Plano Piloto", "publicado": True,
       "fonte_url": "https://example.org/fonte", "verificado_em": "2026-11-05"}
VECTOR = [0.6, 0.8] + [0.0] * 766


class Services:
    def __init__(self, rows=None):
        self.rows = [ROW.copy()] if rows is None else rows
        self.stored = []
        self.digest = "a" * 64
        self.calls = []
        self.embed_status = 200
        self.rpc_result = None

    def handle(self, request):
        self.calls.append(request)
        if request.url.host in {"127.0.0.1", "embeddings.example.test"}:
            assert "apikey" not in request.headers
            if request.url.host == "embeddings.example.test":
                assert request.url.scheme == "https"
                assert request.headers["authorization"] == "Bearer token-de-teste"
            else:
                assert "authorization" not in request.headers
            if request.url.path == "/api/tags":
                return httpx.Response(200, json={"models": [{"name": "embeddinggemma:300m", "digest": self.digest}]})
            assert request.url.path == "/api/embed"  # Nunca chama o Qwen.
            body = json.loads(request.content)
            assert body["truncate"] is False
            assert all(value.startswith("title: ") and " | text: " in value for value in body["input"])
            return httpx.Response(self.embed_status, json={"embeddings": [VECTOR for _ in body["input"]]})
        assert "authorization" not in request.headers
        if request.url.path == "/rest/v1/passeios":
            assert request.headers["apikey"] == SETTINGS.supabase_publishable_key
            assert request.method == "GET"
            offset = int(request.url.params["offset"])
            return httpx.Response(200, json=self.rows[offset:offset + 201])
        assert request.headers["apikey"] == SECRET
        if request.url.path == "/rest/v1/passeios_busca":
            assert request.url.params["catalog_table"] == "eq.passeios"
            offset = int(request.url.params["offset"])
            return httpx.Response(200, json=self.stored[offset:offset + 100])
        assert request.url.path == "/rest/v1/rpc/sincronizar_passeios_busca"
        assert request.method == "POST"
        payload = json.loads(request.content)
        assert payload["p_catalog_table"] == "passeios"
        self.stored = [dict(row, embedding=json.dumps(row["embedding"])) for row in payload["p_documents"]]
        return httpx.Response(200, json=self.rpc_result or {"stored": len(self.stored), "written": len(self.stored), "removed": 0})


def run(service, task):
    async def execute():
        async with httpx.AsyncClient(transport=httpx.MockTransport(service.handle)) as client:
            return await task(client)
    return asyncio.run(execute())


@pytest.mark.parametrize("remote", [False, True])
def test_gera_grava_confere_e_reaproveita_sem_enviar_chave_ao_ollama(remote):
    service = Services()

    async def task(client):
        payload = await prepare_index(SETTINGS, client, [], 8)
        assert payload["generated"] == 1 and payload["reused"] == 0
        row = payload["documents"][0]
        assert row["embedding_input_version"] == INPUT_VERSION
        assert row["metadata"]["adequado_criancas"] is None
        assert len(row["embedding"]) == 768
        assert SECRET not in json.dumps(payload)
        result = await save_index(payload, SETTINGS, client, SECRET)
        assert result["stored"] == 1
        previous = await load_index(SETTINGS, client, SECRET)
        settings = SETTINGS
        if remote:
            settings = replace(SETTINGS, embeddings_url="https://embeddings.example.test",
                               embeddings_api_token="token-de-teste")
        next_payload = await prepare_index(settings, client, previous, 8)
        assert next_payload["generated"] == 0 and next_payload["reused"] == 1
    run(service, task)
    assert sum(request.url.path == "/api/embed" for request in service.calls) == 1
    if remote:
        assert [request.url.path for request in service.calls if request.url.host == "embeddings.example.test"] == [
            "/api/tags", "/api/tags",
        ]


@pytest.mark.parametrize("change", ["content", "source", "digest", "invalid_vector"])
def test_alteracoes_e_vetor_invalido_forcam_nova_geracao(change):
    service = Services()

    async def task(client):
        payload = await prepare_index(SETTINGS, client, [], 8)
        previous = payload["documents"]
        if change == "digest":
            service.digest = "b" * 64
        elif change == "source":
            service.rows[0]["fonte_url"] = "https://example.org/nova-fonte"
        elif change == "content":
            service.rows[0]["descricao"] = "Nova exposição."
        else:
            previous[0]["embedding"] = [0] * 768
        assert (await prepare_index(SETTINGS, client, previous, 8))["generated"] == 1
    run(service, task)


def test_falha_no_lote_nao_chama_gravacao_parcial():
    service = Services([{**ROW, "codigo": str(i)} for i in range(10)])
    service.embed_status = 400

    async def task(client):
        with pytest.raises(IndexingError, match="Falha no lote"):
            await prepare_index(SETTINGS, client, [], 2)
    run(service, task)
    assert all("rpc/" not in request.url.path for request in service.calls)


def test_mudanca_do_modelo_durante_geracao_cancela_colecao():
    service = Services()
    original = service.handle

    def handle(request):
        result = original(request)
        if request.url.path == "/api/embed":
            service.digest = "b" * 64
        return result
    service.handle = handle

    async def task(client):
        with pytest.raises(IndexingError, match="modelo mudou"):
            await prepare_index(SETTINGS, client, [], 8)
    run(service, task)


@pytest.mark.parametrize("settings", [replace(SETTINGS, catalog_source="demo"),
                                     replace(SETTINGS, ollama_embedding_dimensions=512),
                                     replace(SETTINGS, ollama_embedding_model="outro-modelo")])
def test_perfil_invalido_nao_acessa_servicos(settings):
    service = Services()

    async def task(client):
        with pytest.raises(IndexingError):
            await prepare_index(settings, client, [], 8)
    run(service, task)
    assert service.calls == []


@pytest.mark.parametrize("status", [401, 403, 404, 500])
def test_erros_do_banco_tem_mensagem_sem_credenciais(status):
    async def task(client):
        with pytest.raises(IndexingError) as error:
            await load_index(SETTINGS, client, SECRET)
        assert SECRET not in str(error.value)
    service = Services()
    service.handle = lambda request: httpx.Response(status)
    run(service, task)


def test_leitura_do_indice_acima_de_100_sem_perder_registros():
    service = Services()
    service.stored = [{"document_id": str(i)} for i in range(205)]

    async def task(client):
        assert len(await load_index(SETTINGS, client, SECRET)) == 205
    run(service, task)


def test_resposta_de_gravacao_incompleta_nao_e_sucesso():
    service = Services()
    service.rpc_result = {"stored": 0}

    async def task(client):
        payload = await prepare_index(SETTINGS, client, [], 8)
        with pytest.raises(IndexingError, match="quantidade esperada"):
            await save_index(payload, SETTINGS, client, SECRET)
    run(service, task)


def test_vetor_corrompido_na_leitura_apos_gravacao_nao_e_sucesso():
    service = Services()
    original = service.handle

    def handle(request):
        if request.url.path == "/rest/v1/passeios_busca" and service.stored:
            service.stored[0]["embedding"] = json.dumps([1.0] + [0.0] * 767)
        return original(request)
    service.handle = handle

    async def task(client):
        payload = await prepare_index(SETTINGS, client, [], 8)
        with pytest.raises(IndexingError, match="vetor lido"):
            await save_index(payload, SETTINGS, client, SECRET)
    run(service, task)


def test_artefato_sql_preserva_apostrofos_e_nao_contem_credenciais(tmp_path):
    service = Services()

    async def task(client):
        payload = await prepare_index(SETTINGS, client, [], 8)
        prepare_artifacts(payload, tmp_path / "vetores.json", tmp_path / "aplicar.sql")
    run(service, task)
    sql = (tmp_path / "aplicar.sql").read_text()
    assert "Museu d''Arte" in sql
    assert "standard_conforming_strings = on" in sql
    assert SECRET not in sql
    assert json.loads((tmp_path / "vetores.json").read_text())["document_count"] == 1


def test_comando_prepare_nao_grava_e_default_recusa_chave_publica(tmp_path, monkeypatch, capsys):
    service = Services()
    factory = httpx.AsyncClient
    monkeypatch.setattr("backend.index_catalog.Settings.from_env", lambda: SETTINGS)
    monkeypatch.setenv("SUPABASE_SECRET_KEY", SETTINGS.supabase_publishable_key)
    monkeypatch.setattr("backend.index_catalog.httpx.AsyncClient", lambda **kwargs: factory(
        transport=httpx.MockTransport(service.handle), **kwargs,
    ))
    args = ["--vectors", str(tmp_path / "vetores.json"), "--sql", str(tmp_path / "aplicar.sql")]
    assert main(["--prepare-only", *args]) == 0
    assert json.loads(capsys.readouterr().out)["stored"] is False
    assert all("rpc/" not in request.url.path for request in service.calls)
    assert main(args) == 1
    assert "SUPABASE_SECRET_KEY" in capsys.readouterr().err


def test_consulta_usa_formato_compativel_com_documentos():
    assert query_input("  Quero arte em Brasília  ") == "task: search result | query: Quero arte em Brasília"
    with pytest.raises(ValueError):
        query_input(" ")
