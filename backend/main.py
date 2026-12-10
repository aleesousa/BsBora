import asyncio
from collections import defaultdict, deque
from contextlib import asynccontextmanager, suppress
from dataclasses import replace
import os
from time import monotonic
from typing import Any

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import httpx

from .assistant import reply
from .account import PATH as ACCOUNT_PATH, router as account_router
from .config import ROOT, Settings
from .contracts import ChatRequest, ChatResponse, SearchRequest
from .retrieval import SearchResult, search
from .auto_index import logger, watch_catalog
from .index_catalog import IndexingError, write_headers
from .agents import (
    DadosCartaz, EventsAgent, EventsFilter, EventsResponse,
    FinancialAgent, FinancialRequest, FinancialResponse,
    PosterExtraction, PosterReadRequest, read_poster,
    ResultadoConciliacao, StoreCheckRequest, StoreCheckResponse,
    consultar_lojas_comercio, reconcile_multimodal_event,
)
from .agents.planner.leitura_cartaz import ler_cartaz_ocr
from .agents.planner.observability import registrar_tratadores_de_erro
from .agents.planner.router import router as planner_router


class RevalidatedStaticFiles(StaticFiles):
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        # Evita manter uma configuração antiga após trocar as fontes do catálogo.
        response.headers["Cache-Control"] = "no-cache"
        return response


async def obter_catalogo_stores(request: Request) -> list[dict[str, Any]] | None:
    """Dependência para carregar o catálogo de estabelecimentos de forma assíncrona."""
    from .agents import stores as stores_mod

    client = getattr(request.app.state, "client", None)
    if client is None:
        return None
    return await stores_mod.carregar_catalogo_passeios_async(client)


def create_app(settings: Settings | None = None, transport=None):
    settings = settings or Settings.from_env()
    settings.validate()

    @asynccontextmanager
    async def lifespan(app):
        async with httpx.AsyncClient(transport=transport, trust_env=False) as client:
            app.state.client = client
            app.state.index_task = None
            if (settings.auto_index_enabled and settings.catalog_source == "supabase"
                    and settings.catalog_configured and settings.vector_tables):
                secret_key = os.getenv("SUPABASE_SECRET_KEY", "").strip()
                try:
                    write_headers(secret_key)
                except IndexingError:
                    logger.warning("Indexação automática inativa: configure SUPABASE_SECRET_KEY no backend/.env.")
                else:
                    async def watch_sources():
                        await asyncio.gather(*(watch_catalog(
                            replace(settings, catalog_table=table, catalog_tables=()), client, secret_key
                        ) for table in settings.vector_tables))
                    app.state.index_task = asyncio.create_task(
                        watch_sources(), name="catalog-auto-index")
            try:
                yield
            finally:
                if app.state.index_task is not None:
                    app.state.index_task.cancel()
                    with suppress(asyncio.CancelledError):
                        await app.state.index_task

    app = FastAPI(title="BSBora — Assistente", lifespan=lifespan)

    rate_buckets: dict[str, deque[float]] = defaultdict(deque)
    data_rate_buckets: dict[str, deque[float]] = defaultdict(deque)

    @app.middleware("http")
    async def security_headers_and_rate_limit(request, call_next):
        limite = settings.rate_limit_ai_per_minute
        path = request.url.path
        eh_rota_ia = path == "/api/chat" or path.startswith("/api/agents/planner")
        eh_rota_dados = path.startswith("/api/agents/stores/") or path.startswith("/api/agents/events/")
        if limite > 0 and request.method != "OPTIONS" and (eh_rota_ia or eh_rota_dados):
            ip = request.client.host if request.client else "unknown"
            agora = monotonic()
            bucket = rate_buckets[ip] if eh_rota_ia else data_rate_buckets[ip]
            limite_efetivo = limite if eh_rota_ia else max(limite * 3, 120)
            while bucket and agora - bucket[0] > 60.0:
                bucket.popleft()
            if len(bucket) >= limite_efetivo:
                conteudo: dict[str, Any] = {"detail": "Muitas requisições em pouco tempo. Aguarde um minuto."}
                headers_429: dict[str, str] = {}
                if path.startswith("/api/agents/planner"):
                    from uuid import uuid4

                    request_id = uuid4().hex
                    conteudo["request_id"] = request_id
                    headers_429["X-Request-ID"] = request_id
                resp_429 = JSONResponse(status_code=429, content=conteudo, headers=headers_429)
                resp_429.headers.setdefault("X-Content-Type-Options", "nosniff")
                resp_429.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
                resp_429.headers.setdefault("X-Frame-Options", "DENY")
                return resp_429
            bucket.append(agora)
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        if path.startswith(f"{ACCOUNT_PATH}/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_allowed_origins),
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"],
                       expose_headers=["X-Request-ID"])

    # AssistantError, pedido inválido e erro interno; nas rotas do Planejador a resposta
    # leva o request_id do log. As demais rotas mantêm o formato {"detail": ...}.
    registrar_tratadores_de_erro(app)

    @app.get("/api/health")
    async def health():
        # Configurado não significa conexão testada. Não carrega o modelo nem consulta o banco.
        return {"status": "configured" if settings.catalog_configured else "configuration_required",
                "catalog_source": settings.catalog_source, "catalog_table": settings.catalog_table,
                "catalog_tables": list(settings.enabled_tables),
                "model": settings.chat_model, "provider": settings.chat_provider,
                "retrieval": ("demo_text" if settings.catalog_source == "demo" else
                              "hybrid" if len(settings.enabled_tables) > 1 else
                              "semantic" if settings.vector_tables else
                              "hybrid" if settings.event_ranking == "hybrid" and settings.enabled_tables != ("sessoes_cinema",)
                              else "catalog_text"),
                "event_ranking": settings.event_ranking,
                "embedding_model": settings.ollama_embedding_model,
                "embedding_dimensions": settings.ollama_embedding_dimensions}

    @app.get("/api/catalog/freshness")
    async def catalog_freshness():
        """Retorna a data da coleta mais recente das tabelas públicas no Supabase."""
        if settings.catalog_source == "demo" or not settings.catalog_configured:
            return {"catalog_source": settings.catalog_source, "tabelas": {}}
        consultas = (
            ("eventos_brasilia", "coletado_em", "coletado_em.desc"),
            ("sessoes_cinema", "coletado_em", "coletado_em.desc"),
            ("locais_osm", "coletado_em", "coletado_em.desc"),
        )
        headers = {
            "apikey": settings.supabase_publishable_key,
            "Authorization": f"Bearer {settings.supabase_publishable_key}",
        }

        async def _consultar_tabela(tabela: str, campo: str, ordem: str) -> tuple[str, dict[str, Any]]:
            try:
                r = await app.state.client.get(
                    f"{settings.supabase_url}/rest/v1/{tabela}",
                    params={"select": campo, "publicado": "eq.true", "order": ordem, "limit": "1"},
                    headers=headers,
                    timeout=5.0,
                )
                if r.status_code == 200:
                    payload = r.json()
                    if isinstance(payload, list) and payload:
                        return tabela, {"status": "ok", "ultima_coleta": payload[0].get(campo)}
                    return tabela, {"status": "ok", "ultima_coleta": None}
                return tabela, {"status": f"http_{r.status_code}", "ultima_coleta": None}
            except Exception as exc:
                logger.warning("Falha ao consultar frescor da tabela %s: %s", tabela, exc)
                return tabela, {"status": "offline", "ultima_coleta": None}

        async def _contar_grupo_osm(grupo: str) -> tuple[str, int | None]:
            try:
                r = await app.state.client.get(
                    f"{settings.supabase_url}/rest/v1/locais_osm",
                    params={"select": "id_evento", "publicado": "eq.true", "categoria_grupo": f"eq.{grupo}", "limit": "1"},
                    headers={**headers, "Prefer": "count=exact"},
                    timeout=5.0,
                )
                content_range = r.headers.get("content-range", "")
                if r.status_code in (200, 206) and "/" in content_range:
                    total_str = content_range.rsplit("/", 1)[-1]
                    if total_str.isdigit():
                        return grupo, int(total_str)
            except Exception:
                pass
            return grupo, None

        resultados = await asyncio.gather(*(_consultar_tabela(t, c, o) for t, c, o in consultas))
        grupos_res = await asyncio.gather(
            *(_contar_grupo_osm(g) for g in ("gastronomia", "comercio", "cultura", "lazer"))
        )
        grupos_locais_osm = {g: n for g, n in grupos_res if n is not None}
        return {
            "catalog_source": settings.catalog_source,
            "tabelas": dict(resultados),
            "grupos_locais_osm": grupos_locais_osm,
        }

    @app.post("/api/retrieve", response_model=SearchResult)
    async def retrieve(body: SearchRequest):
        return await search(body, settings, app.state.client)

    @app.post("/api/chat", response_model=ChatResponse)
    async def chat(body: ChatRequest):
        return await reply(body, settings, app.state.client)

    @app.post("/api/agents/events/discover", response_model=EventsResponse)
    async def discover_events(body: EventsFilter):
        agent = EventsAgent(settings)
        client = getattr(app.state, "client", None)
        if client is not None:
            return await agent.discover(body, client)
        async with httpx.AsyncClient(trust_env=False) as temp_client:
            return await agent.discover(body, temp_client)

    @app.post("/api/agents/events/reconcile", response_model=ResultadoConciliacao)
    async def reconcile_events(body: DadosCartaz):
        settings_app = getattr(app.state, "settings", settings)
        client = getattr(app.state, "client", None)
        return await reconcile_multimodal_event(body, settings_app, client=client)

    @app.post("/api/agents/financial/evaluate", response_model=FinancialResponse)
    def evaluate_finances(body: FinancialRequest):
        return FinancialAgent().evaluate(body)

    @app.post("/api/agents/stores/check", response_model=StoreCheckResponse)
    async def check_stores(
        body: StoreCheckRequest,
        catalogo: list[dict[str, Any]] | None = Depends(obter_catalogo_stores),
    ):
        return consultar_lojas_comercio(
            termo=body.termo,
            regiao_administrativa=body.regiao_administrativa,
            data_hora=body.data_hora,
            catalogo=catalogo,
            categoria_grupo=body.categoria_grupo,
            subcategoria=body.subcategoria,
        )

    @app.post("/api/agents/poster/read", response_model=PosterExtraction)
    async def extract_poster(body: PosterReadRequest):
        return await asyncio.to_thread(read_poster, body.imagem_base64)

    # Agente Planejador: POST /api/agents/planner/planejar e /detalhar.
    # Reaproveita as configurações e o httpx.AsyncClient desta API.
    app.state.settings = settings
    # /planejar-com-cartaz lê a imagem com o RapidOCR, como /planejar com imagem_cartaz_base64.
    app.state.leitor_cartaz = ler_cartaz_ocr
    app.include_router(planner_router)
    app.include_router(account_router)

    # Um comando serve a API e o frontend; somente dist fica acessível ao navegador.
    app.mount("/", RevalidatedStaticFiles(directory=ROOT / "web/dist", html=True), name="web")
    return app


app = create_app()
