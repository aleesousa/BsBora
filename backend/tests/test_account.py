import json
from uuid import UUID

import httpx
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app


ORIGIN = "https://bsbora.example"
HEADERS = {"Origin": ORIGIN}
USER = {"id": str(UUID(int=1)), "email": "viajante@example.com"}
SECOND = str(UUID(int=2))
CREDENTIALS = {"email": USER["email"], "password": "viajante-seguro"}
SESSION = {"user": USER, "access_token": "access-for-tests", "refresh_token": "refresh-for-tests", "expires_in": 300}
PROFILE = {"name": "Ana", "origin": "Águas Claras"}


def account_client(upstream):
    settings = Settings(supabase_url="https://supabase.example", supabase_publishable_key="sb_publishable_tests",
                        auto_index_enabled=False)
    return TestClient(create_app(settings, transport=httpx.MockTransport(upstream)), base_url=ORIGIN, headers=HEADERS)


def test_cadastro_login_restauracao_e_logout_com_cookies_http_only():
    provider_user = {**USER, "user_metadata": {"bsbora_profile": PROFILE, "extra": "outro dado"}}
    session = {**SESSION, "user": provider_user}
    logged_in = {"user": {**USER, "initialProfile": PROFILE}}

    def upstream(request):
        path = request.url.path
        if path == "/auth/v1/signup":
            assert request.url.params["redirect_to"] == f"{ORIGIN}/"
            assert json.loads(request.content) == {**CREDENTIALS, "data": {"bsbora_profile": PROFILE}}
            return httpx.Response(200, json=provider_user)
        if path == "/auth/v1/token":
            if request.url.params["grant_type"] == "refresh_token":
                assert json.loads(request.content) == {"refresh_token": SESSION["refresh_token"]}
                return httpx.Response(200, json={**session, "access_token": "renewed-for-tests"})
            assert request.url.params["grant_type"] == "password"
            assert json.loads(request.content) == CREDENTIALS
            return httpx.Response(200, json=session)
        if path == "/auth/v1/user":
            return httpx.Response(200, json=provider_user)
        assert path == "/auth/v1/logout"
        assert request.url.params["scope"] == "local"
        assert request.headers["Authorization"] == "Bearer renewed-for-tests"
        return httpx.Response(204)

    with account_client(upstream) as client:
        assert client.post("/api/account/session").json() == {"user": None}
        signup = client.post("/api/account/signup", json={**CREDENTIALS, **PROFILE, "name": "  Ana  "})
        assert signup.json() == {"user": None}
        assert "set-cookie" not in signup.headers
        login = client.post("/api/account/login", json=CREDENTIALS)
        assert login.json() == logged_in
        assert login.headers["cache-control"] == "no-store"
        cookies = login.headers.get_list("set-cookie")
        assert len(cookies) == 2
        assert all("HttpOnly" in cookie and "Secure" in cookie and "Path=/api/account" in cookie for cookie in cookies)
        assert client.post("/api/account/session").json() == logged_in
        client.cookies.delete("bsbora-access")
        restored = client.post("/api/account/session")
        assert restored.json() == logged_in
        assert client.cookies.get("bsbora-access") == "renewed-for-tests"
        assert client.post("/api/account/logout").status_code == 204
        assert client.post("/api/account/session").json() == {"user": None}


def test_conta_anonima_e_origem_externa_nao_chegam_ao_supabase():
    def upstream(request):
        raise AssertionError(f"Requisição indevida: {request.url.path}")

    with account_client(upstream) as client:
        denied = client.post("/api/account/login", headers={"Origin": "https://outra-origem.example"}, json=CREDENTIALS)
        assert denied.status_code == 403
        response = client.get("/api/account/data", params={"user_id": USER["id"], "scope": "site"})
        assert response.status_code == 401


def test_cadastro_exige_nome_e_regiao_do_df():
    def upstream(request):
        raise AssertionError(f"Cadastro inválido enviado: {request.url.path}")

    with account_client(upstream) as client:
        assert client.post("/api/account/signup", json=CREDENTIALS).status_code == 422
        assert client.post("/api/account/signup", json={**CREDENTIALS, **PROFILE, "name": "   "}).status_code == 422
        assert client.post("/api/account/signup", json={**CREDENTIALS, **PROFILE, "origin": "Fora do DF"}).status_code == 400


def test_cadastro_entra_direto_quando_o_supabase_dispensa_confirmacao():
    auto_confirm = False
    fake_user = {**USER, "email": "participante-demo@example.test"}

    def upstream(request):
        if request.url.path == "/auth/v1/settings":
            assert request.method == "GET"
            return httpx.Response(200, json={"mailer_autoconfirm": auto_confirm})
        assert request.url.path == "/auth/v1/signup"
        assert json.loads(request.content)["email"] == fake_user["email"]
        return httpx.Response(200, json={**SESSION, "user": fake_user})

    with account_client(upstream) as client:
        assert client.get("/api/account/signup-options").json() == {"emailConfirmationRequired": True}
        auto_confirm = True
        assert client.get("/api/account/signup-options").json() == {"emailConfirmationRequired": False}
        response = client.post("/api/account/signup", json={**CREDENTIALS, **PROFILE, "email": fake_user["email"]})
        assert response.json() == {"user": fake_user}
        assert "HttpOnly" in response.headers["set-cookie"]


def test_gravacao_acompanha_identidade_e_revisao_do_item():
    revision, updated = str(UUID(int=3)), str(UUID(int=4))
    record = None

    def upstream(request):
        nonlocal record
        if request.url.path == "/auth/v1/token":
            return httpx.Response(200, json=SESSION)
        assert request.url.path == "/rest/v1/bsbora_account_data"
        assert request.headers["Authorization"] == f"Bearer {SESSION['access_token']}"
        if request.method == "GET":
            if request.url.params["user_id"] == f"eq.{SECOND}":
                return httpx.Response(200, json=[])
            return httpx.Response(200, json=[{"revision": record["revision"]}] if record else [])
        body = json.loads(request.content)
        if request.method == "POST":
            if body["user_id"] != USER["id"]:
                return httpx.Response(403, json={"code": "42501"})
            if record:
                return httpx.Response(200, json=[])
        elif request.url.params["revision"] != f"eq.{record['revision']}":
            return httpx.Response(200, json=[])
        record = body
        return httpx.Response(200, json=[{"revision": record["revision"]}])

    with account_client(upstream) as client:
        client.post("/api/account/login", json=CREDENTIALS).raise_for_status()
        path = "/api/account/data"
        change = {"user_id": USER["id"], "scope": "site", "key": "theme", "previous": None, "revision": revision, "value": "dark"}
        assert client.post(path, json=change).json() == {"revision": revision}
        assert client.post(path, json=change).json() == {"revision": revision}
        update = {**change, "previous": revision, "revision": updated, "value": "light"}
        assert client.post(path, json=update).json() == {"revision": updated}
        assert client.post(path, json=change).status_code == 409
        assert client.post(path, json={**change, "user_id": SECOND}).status_code >= 400
        assert client.get(path, params={"user_id": SECOND, "scope": "site"}).json() == {"rows": [], "next": None}
