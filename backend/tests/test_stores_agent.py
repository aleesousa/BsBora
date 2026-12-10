"""Testes unitários para o módulo de Lojas e Funcionamento Comercial (StoresTool)."""

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from fastapi.testclient import TestClient
import pytest

from backend.agents.contracts import StoreCheckRequest, StoreCheckResponse
from backend.agents.stores import (
    StoresTool,
    buscar_local_catalogo,
    carregar_catalogo_passeios,
    consultar_lojas_comercio,
    gerar_links_google_maps,
    normalize_text,
    verificar_funcionamento,
)
from backend.main import create_app

TZ = ZoneInfo("America/Sao_Paulo")
TZ_BRASILIA = TZ


def test_normalize_text():
    assert normalize_text("Feira da Torre de TV") == "feira da torre de tv"
    assert normalize_text("Brasília — Águas Claras") == "brasilia - aguas claras"
    assert normalize_text(None) == ""


def test_verificar_funcionamento_24h():
    res = verificar_funcionamento("Aberto 24h todos os dias")
    assert res["status"] == "aberto"
    assert res["aberto_agora"] is True
    assert "24 horas" in res["mensagem"]


def test_verificar_funcionamento_agendamento():
    res = verificar_funcionamento("Sábados e domingos, 9h às 17h (mediante agendamento)")
    assert res["status"] == "agendamento"
    assert res["aberto_agora"] is None
    assert "agendamento" in res["mensagem"].lower()


def test_verificar_funcionamento_aberto():
    # Terça-feira, 17/11/2026 às 14:30
    dt = datetime(2026, 11, 17, 14, 30, tzinfo=TZ)
    res = verificar_funcionamento("Terça a domingo, 09:00 às 18:45", data_hora=dt)
    assert res["status"] == "aberto"
    assert res["aberto_agora"] is True
    assert "18:45" in res["mensagem"]


def test_verificar_funcionamento_fechado_fora_do_horario():
    # Terça-feira, 17/11/2026 às 21:00 (após o fechamento das 18:45)
    dt = datetime(2026, 11, 17, 21, 0, tzinfo=TZ)
    res = verificar_funcionamento("Terça a domingo, 09:00 às 18:45", data_hora=dt)
    assert res["status"] == "fechado"
    assert res["aberto_agora"] is False
    assert "18:45" in res["mensagem"]


def test_verificar_funcionamento_fechado_dia_da_semana():
    # Segunda-feira, 16/11/2026 às 10:00 (Feira do Guará funciona quarta a domingo)
    dt = datetime(2026, 11, 16, 10, 0, tzinfo=TZ)
    res = verificar_funcionamento("Quarta a domingo, 08:00 às 18:00", data_hora=dt)
    assert res["status"] == "fechado"
    assert res["aberto_agora"] is False
    assert "segunda" in res["mensagem"].lower()


def test_gerar_links_google_maps():
    links = gerar_links_google_maps("Torre de TV", regiao_administrativa="Plano Piloto")
    assert "maps.google.com" in links["maps_local"] or "google.com/maps" in links["maps_local"]
    assert "Torre%20de%20TV" in links["maps_local"]
    assert "Plano%20Piloto" in links["maps_local"]
    assert "lojas" in links["maps_lojas_entorno"].lower()
    assert "destination=" in links["maps_como_chegar"]


def test_consultar_local_no_catalogo():
    # Feira da Torre de TV está presente no catálogo
    resp = consultar_lojas_comercio("Torre de TV de Brasília")
    assert isinstance(resp, StoreCheckResponse)
    assert resp.no_catalogo is True
    assert "Torre de TV" in (resp.nome_local or "")
    assert resp.regiao_administrativa == "Plano Piloto"
    assert "maps.google.com" in resp.maps_local or "google.com/maps" in resp.maps_local
    assert "Ações Rápidas no Google Maps" in resp.resposta_formatada_chat


def test_consultar_local_fora_do_catalogo():
    # Sobradinho não é um ponto individual cadastrado como atração com horário
    resp = consultar_lojas_comercio("Sobradinho")
    assert isinstance(resp, StoreCheckResponse)
    assert resp.no_catalogo is False
    assert resp.status == "desconhecido"
    assert resp.aberto_agora is None
    assert "google.com/maps" in resp.maps_lojas_entorno
    assert "Sobradinho" in resp.maps_lojas_entorno
    assert "não consta no catálogo interno" in resp.resposta_formatada_chat


def test_stores_tool_wrapper():
    tool = StoresTool()
    resp = tool.check("Feira do Guará")
    assert resp.no_catalogo is True
    assert resp.nome_local is not None


def test_endpoint_api_stores_check(monkeypatch):
    # Isola o teste do Supabase real: com `locais_osm` carregado, o resultado depende dos
    # dados do momento (ex.: "Padaria em Samambaia Norte" casava com uma academia).
    from backend.agents import stores as stores_mod

    monkeypatch.setattr(stores_mod, "_supabase_osm_credentials", lambda: None)
    monkeypatch.setattr(stores_mod, "_CATALOG_CACHE", None)
    monkeypatch.setattr(stores_mod, "_CATALOG_CACHE_AT", 0.0)
    app = create_app()
    client = TestClient(app)

    # Consulta de atração existente
    req_payload = {"termo": "Feira da Torre de TV"}
    res = client.post("/api/agents/stores/check", json=req_payload)
    assert res.status_code == 200
    data = res.json()
    assert data["termo_buscado"] == "Feira da Torre de TV"
    assert data["no_catalogo"] is True
    assert "maps_local" in data
    assert "maps_lojas_entorno" in data

    # Consulta de termo genérico fora do catálogo
    req_payload_fora = {"termo": "Padaria em Samambaia Norte"}
    res_fora = client.post("/api/agents/stores/check", json=req_payload_fora)
    assert res_fora.status_code == 200
    data_fora = res_fora.json()
    assert data_fora["no_catalogo"] is False
    assert "Samambaia" in data_fora["maps_lojas_entorno"]


def test_fallback_catalogo_csv_quando_sem_vetores_json(tmp_path: Path):
    """Garante funcionamento em clones limpos / CI sem dados/busca/vetores.json."""
    vetores_inexistente = tmp_path / "vetores_inexistente.json"
    catalogo_csv = carregar_catalogo_passeios(caminho_vetores=vetores_inexistente, usar_cache=False)

    assert len(catalogo_csv) > 0
    dt = datetime(2026, 11, 17, 14, 30, tzinfo=TZ)

    resp_torre = consultar_lojas_comercio("Torre de TV de Brasília", data_hora=dt, catalogo=catalogo_csv)
    assert resp_torre.no_catalogo is True
    assert resp_torre.codigo_local == "PSS-001"
    assert resp_torre.regiao_administrativa == "Plano Piloto"
    assert resp_torre.aberto_agora is True

    resp_feira = consultar_lojas_comercio("Feira do Guará", data_hora=dt, catalogo=catalogo_csv)
    assert resp_feira.no_catalogo is True
    assert resp_feira.codigo_local == "PSS-027"
    assert resp_feira.regiao_administrativa == "Guará"


def test_verificar_funcionamento_osm_opening_hours():
    # Terça a domingo, 18h-24h, segunda fechado ("Mo off")
    horarios_bar = "Tu-Su 18:00-24:00; Mo off"
    segunda_20h = datetime(2026, 11, 16, 20, 0, tzinfo=TZ_BRASILIA)
    sexta_20h = datetime(2026, 11, 20, 20, 0, tzinfo=TZ_BRASILIA)
    assert verificar_funcionamento(horarios_bar, segunda_20h)["aberto_agora"] is False
    assert verificar_funcionamento(horarios_bar, sexta_20h)["aberto_agora"] is True

    # Faixa que cruza a meia-noite (18:00-01:00)
    horarios_pub = "Mo-Su 18:00-01:00"
    sabado_00h30 = datetime(2026, 11, 21, 0, 30, tzinfo=TZ_BRASILIA)
    assert verificar_funcionamento(horarios_pub, sabado_00h30)["aberto_agora"] is True

    # Fr 18:00-02:00 -> fechado na sexta à 01h e aberto no sábado à 01h
    sexta_01h = datetime(2026, 11, 20, 1, 0, tzinfo=TZ_BRASILIA)
    sabado_01h = datetime(2026, 11, 21, 1, 0, tzinfo=TZ_BRASILIA)
    assert verificar_funcionamento("Fr 18:00-02:00", sexta_01h)["aberto_agora"] is False
    assert verificar_funcionamento("Fr 18:00-02:00", sabado_01h)["aberto_agora"] is True

    # 24/7
    assert verificar_funcionamento("24/7", sexta_20h)["aberto_agora"] is True


def test_consultar_lojas_osm_por_nome_subcategoria_e_grounding(monkeypatch):
    catalogo_osm = [
        {
            "title": "Baco Pizzaria",
            "metadata": {
                "codigo": "OSM-node-2419423774",
                "nome": "Baco Pizzaria",
                "regiao_administrativa": "Plano Piloto",
                "endereco": "Brasília - DF",
                "horarios": "",
                "categoria_grupo": "gastronomia",
                "subcategoria": "pizzaria",
            },
        },
        {
            "title": "Giraffas",
            "metadata": {
                "codigo": "OSM-node-959852116",
                "nome": "Giraffas",
                "regiao_administrativa": "Ceilândia",
                "endereco": "EQNN 7/9, Ceilândia, Brasília - DF",
                "horarios": "Mo-Su 11:00-23:00",
                "categoria_grupo": "gastronomia",
                "subcategoria": "fast_food",
            },
        },
    ]

    # 1. Local OSM sem opening_hours mantém grounding (status desconhecido, não inventa horário)
    res_baco = consultar_lojas_comercio("Baco Pizzaria", catalogo=catalogo_osm)
    assert res_baco.no_catalogo is True
    assert res_baco.status == "desconhecido"
    assert res_baco.aberto_agora is None

    # 2. Busca por subcategoria + RA encontra o estabelecimento e avalia o horário OSM
    sexta_14h = datetime(2026, 11, 20, 14, 0, tzinfo=TZ_BRASILIA)
    res_fast = consultar_lojas_comercio(
        "fast food",
        regiao_administrativa="Ceilândia",
        data_hora=sexta_14h,
        catalogo=catalogo_osm,
        categoria_grupo="gastronomia",
        subcategoria="fast_food",
    )
    assert res_fast.no_catalogo is True
    assert res_fast.nome_local == "Giraffas"
    assert res_fast.aberto_agora is True

    # 3. Endpoint HTTP aceita categoria_grupo e subcategoria no payload
    from backend.main import obter_catalogo_stores

    app = create_app()
    app.dependency_overrides[obter_catalogo_stores] = lambda: catalogo_osm
    with TestClient(app) as client:
        resp = client.post(
            "/api/agents/stores/check",
            json={
                "termo": "pizzaria",
                "regiao_administrativa": "Plano Piloto",
                "categoria_grupo": "gastronomia",
                "subcategoria": "pizzaria",
            },
        )
        assert resp.status_code == 200
        dados = resp.json()
        assert dados["no_catalogo"] is True
        assert dados["nome_local"] == "Baco Pizzaria"


def test_buscar_entorno_por_coordenada():
    from backend.agents.stores import buscar_entorno_por_coordenada

    catalogo_geo = [
        {
            "title": "Café Perto",
            "metadata": {
                "codigo": "OSM-1", "nome": "Café Perto",
                "categoria_grupo": "gastronomia", "subcategoria": "cafeteria",
                "regiao_administrativa": "Plano Piloto", "endereco": "Asa Sul",
                "horarios": "Mo-Su 08:00-22:00", "latitude": -15.7980, "longitude": -47.8920,
            },
        },
        {
            "title": "Pizzaria Longe",
            "metadata": {
                "codigo": "OSM-2", "nome": "Pizzaria Longe",
                "categoria_grupo": "gastronomia", "subcategoria": "pizzaria",
                "regiao_administrativa": "Gama", "endereco": "Gama",
                "horarios": "Mo-Su 18:00-23:00", "latitude": -16.0178, "longitude": -48.0647,
            },
        },
    ]
    sexta_14h = datetime(2026, 11, 20, 14, 0, tzinfo=TZ_BRASILIA)
    proximos = buscar_entorno_por_coordenada(
        -15.7975, -47.8919,
        subcategorias=("cafeteria", "pizzaria"),
        data_hora=sexta_14h,
        raio_km=2.0,
        catalogo=catalogo_geo,
    )
    assert len(proximos) == 1
    assert proximos[0]["nome"] == "Café Perto"
    assert proximos[0]["aberto_agora"] is True


def test_indice_parcial_complementa_com_csv_funcao_e_api(tmp_path: Path, monkeypatch):
    """Garante que um vetores.json parcial (10 registros) ainda encontre PSS-001 via função e API."""
    import json
    from backend.agents import stores as stores_mod

    vetores_parcial = tmp_path / "vetores_parcial.json"
    docs = [
        {
            "id": f"PSS-9{i:02d}",
            "text": f"Local Teste {i}",
            "metadata": {"codigo": f"PSS-9{i:02d}", "nome": f"Local Teste {i}", "regiao_administrativa": "Plano Piloto"},
        }
        for i in range(10)
    ]
    vetores_parcial.write_text(json.dumps({"documents": docs}), encoding="utf-8")

    catalogo_mesclado = carregar_catalogo_passeios(caminho_vetores=vetores_parcial, usar_cache=False)
    dt = datetime(2026, 11, 17, 14, 30, tzinfo=TZ)

    resp_func = consultar_lojas_comercio("Feira da Torre de TV", data_hora=dt, catalogo=catalogo_mesclado)
    assert resp_func.no_catalogo is True
    assert resp_func.codigo_local == "PSS-001"

    from backend.main import obter_catalogo_stores

    app = create_app()
    app.dependency_overrides[obter_catalogo_stores] = lambda: catalogo_mesclado
    client = TestClient(app)
    res_api = client.post("/api/agents/stores/check", json={"termo": "Feira da Torre de TV"})
    assert res_api.status_code == 200
    data = res_api.json()
    assert data["no_catalogo"] is True
    assert data["codigo_local"] == "PSS-001"


def test_filtros_nao_fazem_fallback_para_catalogo_ou_primeiro_item():
    """Busca com nome inexistente ou RA sem resultado não deve devolver outro item."""
    catalogo_osm = [
        {
            "title": "Baco Pizzaria",
            "metadata": {
                "codigo": "OSM-node-2419423774",
                "nome": "Baco Pizzaria",
                "regiao_administrativa": "Plano Piloto",
                "categoria_grupo": "gastronomia",
                "subcategoria": "pizzaria",
            },
        }
    ]
    res_inexistente = consultar_lojas_comercio(
        "Pizzaria Inexistente", subcategoria="pizzaria", catalogo=catalogo_osm
    )
    assert res_inexistente.no_catalogo is False
    assert res_inexistente.nome_local is None

    res_ra_vazia = consultar_lojas_comercio(
        "pizzaria", regiao_administrativa="Sobradinho", subcategoria="pizzaria", catalogo=catalogo_osm
    )
    assert res_ra_vazia.no_catalogo is False
    assert res_ra_vazia.nome_local is None


def test_api_stores_check_consulta_locais_osm_supabase(monkeypatch):
    """Confirma que um local vindo de `locais_osm` no Supabase aparece na resposta da API."""
    import httpx
    from backend.agents import stores as stores_mod

    monkeypatch.setenv("SUPABASE_URL", "https://exemplo.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_teste")
    monkeypatch.setattr(stores_mod, "_CATALOG_CACHE", None)
    monkeypatch.setattr(stores_mod, "_CATALOG_CACHE_AT", 0.0)

    payload = [
        {
            "id_evento": "OSM-node-88888",
            "nome_evento": "Café Coletado Supabase",
            "categoria": "Cafeterias",
            "categoria_grupo": "gastronomia",
            "subcategoria": "cafeteria",
            "regiao_administrativa": "Plano Piloto",
            "endereco": "CLN 205, Asa Norte, Brasília - DF",
            "horario_funcionamento": "Mo-Su 08:00-20:00",
        }
    ]
    app = create_app()
    with TestClient(app) as client:
        app.state.client = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda req: httpx.Response(200, json=payload))
        )
        resp = client.post("/api/agents/stores/check", json={"termo": "Café Coletado Supabase"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["no_catalogo"] is True
        assert data["codigo_local"] == "OSM-node-88888"
    monkeypatch.setattr(stores_mod, "_CATALOG_CACHE", None)


def test_cache_tenta_novamente_apos_503_e_pagina_alem_de_1000(monkeypatch):
    """Após HTTP 503 o fallback não trava o cache, e a consulta pagina além dos primeiros 1.000 locais."""
    import httpx
    from backend.agents import stores as stores_mod

    monkeypatch.setenv("SUPABASE_URL", "https://exemplo.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_teste")
    monkeypatch.setattr(stores_mod, "_CATALOG_CACHE", None)
    monkeypatch.setattr(stores_mod, "_CATALOG_CACHE_AT", 0.0)

    chamadas = {"n": 0}
    pagina_1 = [
        {
            "id_evento": f"OSM-node-{i}",
            "nome_evento": f"Local {i}",
            "categoria_grupo": "gastronomia",
            "subcategoria": "bar",
            "regiao_administrativa": "Plano Piloto",
        }
        for i in range(1000)
    ]
    pagina_2 = [
        {
            "id_evento": "OSM-node-1001",
            "nome_evento": "Bistrô Página Dois",
            "categoria_grupo": "gastronomia",
            "subcategoria": "restaurante",
            "regiao_administrativa": "Águas Claras",
            "horario_funcionamento": "Mo-Su 11:00-22:00",
        }
    ]

    def fake_transport(request: httpx.Request) -> httpx.Response:
        chamadas["n"] += 1
        if chamadas["n"] == 1:
            return httpx.Response(503, json=[])
        offset = int(request.url.params.get("offset", "0"))
        return httpx.Response(200, json=pagina_1 if offset == 0 else pagina_2)

    app = create_app()
    with TestClient(app) as client:
        app.state.client = httpx.AsyncClient(transport=httpx.MockTransport(fake_transport))
        # 1a chamada: Supabase retorna 503 -> usa fallback local e NÃO trava o cache
        r1 = client.post("/api/agents/stores/check", json={"termo": "Bistrô Página Dois"})
        assert r1.status_code == 200
        assert r1.json()["no_catalogo"] is False
        assert stores_mod._CATALOG_CACHE is None

        # 2a chamada: Supabase volta (200) e pagina além dos 1.000 registros -> encontra item 1001
        r2 = client.post("/api/agents/stores/check", json={"termo": "Bistrô Página Dois"})
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["no_catalogo"] is True
        assert d2["codigo_local"] == "OSM-node-1001"
    monkeypatch.setattr(stores_mod, "_CATALOG_CACHE", None)
    monkeypatch.setattr(stores_mod, "_CATALOG_CACHE_AT", 0.0)


def test_aviso_horario_antigo_coletado_em():
    """Exibe aviso discreto apenas quando a coleta OSM tem mais de 14 dias."""
    catalogo = [
        {
            "title": "Bar Antigo",
            "metadata": {
                "codigo": "OSM-node-777",
                "nome": "Bar Antigo",
                "regiao_administrativa": "Plano Piloto",
                "horarios": "Mo-Su 18:00-23:00",
                "coletado_em": "2026-11-01T10:00:00-03:00",
            },
        },
        {
            "title": "Bar Recente",
            "metadata": {
                "codigo": "OSM-node-778",
                "nome": "Bar Recente",
                "regiao_administrativa": "Plano Piloto",
                "horarios": "Mo-Su 18:00-23:00",
                "coletado_em": "2026-12-01T10:00:00-03:00",
            },
        },
    ]
    ref = datetime(2026, 12, 3, 20, 0, tzinfo=TZ)
    res_antigo = consultar_lojas_comercio("Bar Antigo", data_hora=ref, catalogo=catalogo)
    assert res_antigo.coletado_em == "2026-11-01T10:00:00-03:00"
    assert "01/11/2026" in res_antigo.resposta_formatada_chat
    assert "confirme o horário no link do Google Maps" in res_antigo.resposta_formatada_chat

    res_recente = consultar_lojas_comercio("Bar Recente", data_hora=ref, catalogo=catalogo)
    assert res_recente.coletado_em == "2026-12-01T10:00:00-03:00"
    assert "confirme o horário no link do Google Maps" not in res_recente.resposta_formatada_chat


def test_endpoint_catalog_freshness_demo_200_e_erro():
    """Valida GET /api/catalog/freshness em modo demo, sucesso (200) e falha de rede."""
    import httpx
    from backend.config import Settings

    # 1. Modo demo
    app_demo = create_app(Settings(catalog_source="demo"))
    with TestClient(app_demo) as c_demo:
        r_demo = c_demo.get("/api/catalog/freshness")
        assert r_demo.status_code == 200
        assert r_demo.json() == {"catalog_source": "demo", "tabelas": {}}

    # 2. Sucesso (200) + erro (500 / exceção) com MockTransport
    def handler(request: httpx.Request) -> httpx.Response:
        if "locais_osm" in str(request.url):
            raise httpx.ConnectTimeout("timeout")
        if "sessoes_cinema" in str(request.url):
            return httpx.Response(500, json={"error": "fail"})
        return httpx.Response(200, json=[{"coletado_em": "2026-12-03T10:00:00-03:00"}])

    settings_supa = Settings(
        catalog_source="supabase",
        supabase_url="https://exemplo.supabase.co",
        supabase_publishable_key="sb_publishable_teste",
    )
    app_supa = create_app(settings_supa, transport=httpx.MockTransport(handler))
    with TestClient(app_supa) as c_supa:
        r_supa = c_supa.get("/api/catalog/freshness")
        assert r_supa.status_code == 200
        dados = r_supa.json()["tabelas"]
        assert dados["eventos_brasilia"] == {"status": "ok", "ultima_coleta": "2026-12-03T10:00:00-03:00"}
        assert dados["sessoes_cinema"]["status"] == "http_500"
        assert dados["locais_osm"]["status"] == "offline"


def test_security_headers_e_rate_limit_rotas_ia():
    """Valida headers de segurança HTTP e rate limit 429 nas rotas de IA."""
    from backend.config import Settings

    app = create_app(Settings(catalog_source="demo", rate_limit_ai_per_minute=1))
    with TestClient(app) as client:
        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        assert r_health.headers.get("x-content-type-options") == "nosniff"
        assert r_health.headers.get("x-frame-options") == "DENY"

        # Pré-requisição OPTIONS com Origin válido não consome cota do rate limit
        origin = "http://localhost:4173"
        r_opt = client.options(
            "/api/agents/planner/planejar",
            headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
        )
        assert r_opt.status_code == 200
        assert r_opt.headers.get("access-control-allow-origin") == origin

        # 1a chamada ao /api/agents/planner/planejar consome a cota (pode dar 422 por payload vazio, mas já conta no rate limit)
        r1 = client.post("/api/agents/planner/planejar", json={}, headers={"Origin": origin})
        assert r1.status_code != 429
        # 2a chamada no mesmo minuto excede rate_limit_ai_per_minute=1 -> 429 com CORS, X-Request-ID e request_id
        r2 = client.post("/api/agents/planner/planejar", json={}, headers={"Origin": origin})
        assert r2.status_code == 429
        assert r2.headers.get("access-control-allow-origin") == origin
        assert r2.headers.get("x-content-type-options") == "nosniff"
        req_id = r2.headers.get("X-Request-ID")
        assert req_id and len(req_id) == 32
        assert r2.json().get("request_id") == req_id

        # Em /api/chat o 429 também traz CORS, mas mantém o contrato sem request_id
        r_chat = client.post("/api/chat", json={"message": "oi"}, headers={"Origin": origin})
        assert r_chat.status_code == 429
        assert r_chat.headers.get("access-control-allow-origin") == origin
        assert "request_id" not in r_chat.json()


# --- #146: local de outra categoria não pode responder por uma busca de categoria + região ---

def _doc_osm(codigo, nome, subcategoria, regiao):
    return {"title": nome, "metadata": {
        "codigo": codigo, "nome": nome, "subcategoria": subcategoria, "categoria_grupo": "",
        "regiao_administrativa": regiao, "endereco": "", "horarios": "", "categoria": "",
    }}


CATALOGO_146 = [
    {"title": "Torre de TV de Brasília", "metadata": {
        "codigo": "PSS-001", "nome": "Torre de TV de Brasília", "regiao_administrativa": "Plano Piloto",
        "endereco": "", "horarios": "", "categoria": "Ar livre"}},
    {"title": "Pontão do Lago Sul", "metadata": {
        "codigo": "PSS-021", "nome": "Pontão do Lago Sul", "regiao_administrativa": "Lago Sul",
        "endereco": "", "horarios": "", "categoria": "Gastronomia"}},
    _doc_osm("OVR-gym", "Academia World Gym Samambaia Norte", "academia_lazer", "Samambaia"),
    _doc_osm("OVR-farm", "Farm", "moda_vestuario", "Taguatinga"),
    _doc_osm("OVR-cartorio", "Cartório Ceilândia Norte", "biblioteca", "Ceilândia"),
    _doc_osm("OSM-node-1", "Padaria Pão Quente", "padaria", "Samambaia"),
]


@pytest.mark.parametrize("termo", [
    "Padaria em Samambaia Norte",      # caso da issue: devolvia a academia
    "Farmácia em Taguatinga Sul",      # "farm" casava como pedaço de "farmácia"
    "Mercado em Ceilândia Norte",      # só a região coincidia com um cartório
    "Restaurante no Lago Sul",         # só a região coincidia com o Pontão
])
def test_busca_por_categoria_e_regiao_nao_devolve_local_de_outra_categoria(termo):
    assert buscar_local_catalogo(termo, catalogo=CATALOGO_146) is None
    resp = consultar_lojas_comercio(termo, catalogo=CATALOGO_146)
    assert resp.no_catalogo is False
    assert "google.com/maps" in resp.maps_lojas_entorno  # mantém a busca no Google Maps


@pytest.mark.parametrize("termo,codigo", [
    ("Academia World Gym Samambaia Norte", "OVR-gym"),  # nome exato continua valendo
    ("Padaria Pão Quente", "OSM-node-1"),               # local da categoria pedida, pelo nome
    ("passeio na Torre de TV de Brasília", "PSS-001"),  # catálogo curado sem mudança
    ("Pontão do Lago Sul", "PSS-021"),
])
def test_buscas_legitimas_continuam_encontrando_o_local(termo, codigo):
    doc = buscar_local_catalogo(termo, catalogo=CATALOGO_146)
    assert doc is not None and doc["metadata"]["codigo"] == codigo


def test_prefixo_ovr_e_tratado_como_osm_nas_etapas_aproximadas():
    # Etapa 4 (sobreposição de palavras) é só para o catálogo curado. Antes, o filtro só
    # reconhecia "OSM-", e um item "OVR-" casava por duas palavras em qualquer ordem.
    catalogo = [_doc_osm("OVR-x", "Cartório Central Norte", "biblioteca", "Ceilândia")]
    assert buscar_local_catalogo("central do cartório", catalogo=catalogo) is None
    curado = [{"title": "Cartório Central Norte", "metadata": {
        "codigo": "PSS-999", "nome": "Cartório Central Norte", "regiao_administrativa": "Ceilândia",
        "endereco": "", "horarios": "", "categoria": ""}}]
    assert buscar_local_catalogo("central do cartório", catalogo=curado)["metadata"]["codigo"] == "PSS-999"
