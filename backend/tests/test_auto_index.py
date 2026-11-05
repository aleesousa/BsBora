import asyncio
from dataclasses import replace
import logging

import httpx
import pytest

from backend.auto_index import sync_once, watch_catalog
from backend.config import Settings
from backend.main import create_app
from backend.tests.test_index_catalog import ROW, SECRET, SETTINGS, Services, run


def test_publicar_editar_despublicar_e_republicar():
    service = Services([])

    async def task(client):
        assert (await sync_once(SETTINGS, client, SECRET))["status"] == "unchanged"
        service.rows = [ROW.copy()]
        assert (await sync_once(SETTINGS, client, SECRET))["generated"] == 1
        # Outro passeio publicado reaproveita o vetor do primeiro.
        service.rows.append({**ROW, "codigo": "BSB-002", "nome": "Outro museu"})
        result = await sync_once(SETTINGS, client, SECRET)
        assert (result["generated"], result["reused"], result["stored"]) == (1, 1, 2)
        # Simula o trigger real, que remove o documento em qualquer UPDATE.
        service.rows[0]["descricao"] = "Exposição atualizada."
        service.stored = [row for row in service.stored if row["codigo"] != ROW["codigo"]]
        assert (await sync_once(SETTINGS, client, SECRET))["generated"] == 1
        service.rows[0]["publicado"] = False
        service.stored = [row for row in service.stored if row["codigo"] != ROW["codigo"]]
        assert (await sync_once(SETTINGS, client, SECRET))["status"] == "unchanged"
        assert [row["codigo"] for row in service.stored] == ["BSB-002"]
        service.rows[0]["publicado"] = True
        assert (await sync_once(SETTINGS, client, SECRET))["generated"] == 1
        assert len(service.stored) == 2

    run(service, task)


def test_sem_mudancas_nao_gera_vetores_nem_grava_novamente():
    service = Services()

    async def task(client):
        await sync_once(SETTINGS, client, SECRET)
        service.calls.clear()
        assert (await sync_once(SETTINGS, client, SECRET))["status"] == "unchanged"

    run(service, task)
    assert not any(request.url.path == "/api/embed" or request.method == "POST" for request in service.calls)


def test_remove_documentos_que_sairam_do_catalogo():
    service = Services()

    async def task(client):
        await sync_once(SETTINGS, client, SECRET)
        service.rows = []
        assert (await sync_once(SETTINGS, client, SECRET))["stored"] == 0
        assert service.stored == []

    run(service, task)


@pytest.mark.parametrize("failure", ["ollama", "supabase"])
def test_worker_tenta_novamente_apos_falha_e_nao_sobrepoe_execucoes(monkeypatch, caplog, failure):
    service = Services()
    if failure == "ollama":
        service.embed_status = 503
    original = service.handle
    unavailable = True

    def handle(request):
        if failure == "supabase" and unavailable and request.url.host == "example.supabase.co":
            return httpx.Response(503)
        return original(request)

    async def task(client):
        waits = 0

        async def pause(interval):
            nonlocal waits, unavailable
            waits += 1
            assert interval == 30
            if waits == 1:
                assert not service.stored  # Falha não grava uma coleção parcial.
                unavailable = False
                service.embed_status = 200
            else:
                assert len(service.stored) == 1
                raise asyncio.CancelledError

        monkeypatch.setattr("backend.auto_index.asyncio.sleep", pause)
        with pytest.raises(asyncio.CancelledError):
            await watch_catalog(SETTINGS, client, SECRET)
        assert waits == 2

    service.handle = handle
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        run(service, task)
    assert "Nova tentativa" in caplog.text
    assert "Índice atualizado e verificado" in caplog.text
    assert SECRET not in caplog.text


def test_api_inicia_verificacao_e_cancela_worker_ao_encerrar(monkeypatch):
    service = Services()
    monkeypatch.setenv("SUPABASE_SECRET_KEY", SECRET)
    app = create_app(SETTINGS, httpx.MockTransport(service.handle))

    async def execute():
        async with app.router.lifespan_context(app):
            worker = app.state.index_task
            assert worker is not None
            async with asyncio.timeout(3):
                while not service.stored:
                    await asyncio.sleep(0.001)
            assert not worker.done()
        assert worker.cancelled()
        assert app.state.client.is_closed

    asyncio.run(execute())


@pytest.mark.parametrize("mode", ["disabled", "demo", "missing_key", "public_key", "unconfigured"])
def test_api_sem_indexador_preserva_funcionamento(monkeypatch, mode):
    settings = SETTINGS
    monkeypatch.setenv("SUPABASE_SECRET_KEY", SECRET)
    if mode == "disabled":
        settings = replace(settings, auto_index_enabled=False)
    elif mode == "demo":
        settings = replace(settings, catalog_source="demo")
    elif mode == "missing_key":
        monkeypatch.delenv("SUPABASE_SECRET_KEY")
    elif mode == "public_key":
        monkeypatch.setenv("SUPABASE_SECRET_KEY", SETTINGS.supabase_publishable_key)
    else:
        settings = replace(settings, supabase_url="")
    service = Services()
    app = create_app(settings, httpx.MockTransport(service.handle))

    async def execute():
        async with app.router.lifespan_context(app):
            assert app.state.index_task is None
            assert not app.state.client.is_closed

    asyncio.run(execute())
    assert not service.calls


def test_configuracao_automatica_padrao_e_personalizada(monkeypatch):
    monkeypatch.setattr("backend.config.load_dotenv", lambda _: None)
    monkeypatch.delenv("AUTO_INDEX_ENABLED", raising=False)
    monkeypatch.delenv("AUTO_INDEX_INTERVAL_SECONDS", raising=False)
    settings = Settings.from_env()
    assert settings.auto_index_enabled and settings.auto_index_interval_seconds == 30
    monkeypatch.setenv("AUTO_INDEX_ENABLED", "false")
    monkeypatch.setenv("AUTO_INDEX_INTERVAL_SECONDS", "60")
    settings = Settings.from_env()
    assert not settings.auto_index_enabled and settings.auto_index_interval_seconds == 60
    monkeypatch.setenv("AUTO_INDEX_ENABLED", "talvez")
    with pytest.raises(ValueError, match="AUTO_INDEX_ENABLED"):
        Settings.from_env()


@pytest.mark.parametrize("interval", [0, -1, 3601])
def test_intervalo_invalido_e_recusado(interval):
    with pytest.raises(ValueError, match="AUTO_INDEX_INTERVAL_SECONDS"):
        replace(SETTINGS, auto_index_interval_seconds=interval).validate()
