"""Sessões da web e dados privados da conta no Supabase."""

from contextlib import suppress
from typing import Annotated, Any
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field, SecretStr, StringConstraints

from .agents.weather import RA_CANONICAL_NAMES

PATH = "/api/account"
ACCESS = "bsbora-access"
REFRESH = "bsbora-refresh"
TABLE = "/rest/v1/bsbora_account_data"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
SCOPE_PATTERN = r"^[a-z0-9_,:-]{1,180}$"
KEY_PATTERN = r"^(planning|favorites|theme|sidebar|activeChat|chat:[a-z0-9-]{1,80})$"
REGIONS = frozenset(RA_CANONICAL_NAMES.values())
Email = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+$")]


def same_origin(request: Request) -> None:
    if request.method == "GET":
        return
    try:
        origin = urlsplit(request.headers.get("origin", ""))
    except ValueError:
        raise HTTPException(403, "Origem inválida.") from None
    if (origin.netloc != request.url.netloc or origin.scheme not in {"https", "http"} or origin.path
            or origin.username or origin.query or origin.fragment
            or (origin.scheme == "http" and origin.hostname not in LOCAL_HOSTS)):
        raise HTTPException(403, "Abra o BsBora no endereço oficial para continuar.")


class AccountRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            try:
                return await handler(request)
            except RequestValidationError as error:
                raise HTTPException(422, "Confira os dados preenchidos e tente novamente.") from error

        return handle


router = APIRouter(prefix=PATH, dependencies=[Depends(same_origin)], route_class=AccountRoute)


class Credentials(BaseModel):
    email: Email
    password: SecretStr = Field(min_length=1, max_length=72)


class SignupCredentials(Credentials):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    origin: str = Field(min_length=1, max_length=100)


class EmailChange(BaseModel):
    user_id: UUID
    email: Email


class PasswordChange(BaseModel):
    user_id: UUID
    current_password: SecretStr = Field(min_length=1, max_length=72)
    password: SecretStr = Field(min_length=1, max_length=72)


class AccountChange(BaseModel):
    user_id: UUID
    scope: str = Field(pattern=SCOPE_PATTERN)
    key: str = Field(pattern=KEY_PATTERN)
    previous: UUID | None
    revision: UUID
    value: dict | list | str | None


async def supabase(request: Request, method: str, path: str, *, token: str = "", **options) -> httpx.Response:
    settings = request.app.state.settings
    if not settings.supabase_url.startswith("https://") or not settings.supabase_publishable_key.startswith("sb_publishable_"):
        raise HTTPException(503, "O login ainda não foi configurado neste ambiente. Você pode entrar como visitante.")
    headers = {"apikey": settings.supabase_publishable_key, **options.pop("headers", {})}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        response = await request.app.state.client.request(
            method, settings.supabase_url + path, headers=headers, timeout=12, **options,
        )
    except httpx.RequestError as error:
        raise HTTPException(503, "Não foi possível conectar à sua conta. Tente novamente.") from error
    if response.status_code >= 500:
        raise HTTPException(503, "O serviço de contas está indisponível. Tente novamente.")
    return response


def cookie_options(request: Request) -> dict[str, Any]:
    return {"path": PATH, "secure": request.url.scheme == "https" or request.url.hostname not in LOCAL_HOSTS,
            "httponly": True, "samesite": "lax"}


def clear_session(request: Request, response: Response) -> None:
    for name in (ACCESS, REFRESH):
        response.delete_cookie(name, **cookie_options(request))


def account(user: dict) -> dict:
    result = {"id": user["id"], "email": user.get("email", "")}
    metadata = user.get("user_metadata")
    profile = metadata.get("bsbora_profile") if isinstance(metadata, dict) else None
    if isinstance(profile, dict):
        name, origin = profile.get("name"), profile.get("origin")
        if isinstance(name, str) and 1 <= len(name.strip()) <= 40 and isinstance(origin, str) and origin in REGIONS:
            result["initialProfile"] = {"name": name.strip(), "origin": origin}
    return result


def set_session(request: Request, response: Response, session: dict) -> dict:
    options = cookie_options(request)
    response.set_cookie(ACCESS, session["access_token"], max_age=session["expires_in"], **options)
    response.set_cookie(REFRESH, session["refresh_token"], max_age=30 * 24 * 60 * 60, **options)
    return account(session["user"])


def check_auth(response: httpx.Response, *, invalid_credentials: str = "E-mail ou senha incorretos.") -> None:
    if response.is_success:
        return
    if response.status_code == 429:
        raise HTTPException(429, "Muitas tentativas em pouco tempo. Aguarde antes de tentar novamente.")
    try:
        error = response.json()
    except ValueError:
        error = {}
    code = error.get("error_code") or error.get("code")
    messages = {
        "invalid_credentials": invalid_credentials,
        "email_not_confirmed": "Confirme seu e-mail pelo link que enviamos e depois entre na conta.",
        "weak_password": "Escolha uma senha mais forte, com letras, números e símbolos.",
        "email_address_invalid": "Confira se o endereço de e-mail está correto.",
        "signup_disabled": "O cadastro está indisponível no momento. Você pode entrar como visitante.",
        "email_address_not_authorized": "O envio de e-mails de cadastro está indisponível neste ambiente.",
        "email_exists": "Esse endereço de e-mail já está em uso.",
        "same_password": "Escolha uma senha diferente da atual.",
        "current_password_mismatch": "A senha atual está incorreta.",
    }
    raise HTTPException(400, messages.get(code, "Não foi possível concluir o acesso. Confira os dados e tente novamente."))


def auth_body(credentials: Credentials) -> dict[str, str]:
    return {"email": credentials.email.lower(), "password": credentials.password.get_secret_value()}


def validate_new_password(password: str) -> None:
    if len(password) < 8 or len(password.encode()) > 72:
        raise HTTPException(400, "Use uma senha com pelo menos 8 caracteres e até 72 bytes.")


async def password_session(request: Request, email: str, password: str, **error_messages) -> dict:
    result = await supabase(request, "POST", "/auth/v1/token", json={"email": email, "password": password},
                            params={"grant_type": "password"})
    check_auth(result, **error_messages)
    return result.json()


@router.get("/signup-options")
async def signup_options(request: Request):
    result = await supabase(request, "GET", "/auth/v1/settings")
    check_auth(result)
    return {"emailConfirmationRequired": result.json().get("mailer_autoconfirm") is not True}


@router.post("/signup")
async def sign_up(request: Request, response: Response, credentials: SignupCredentials):
    body = auth_body(credentials)
    validate_new_password(body["password"])
    if credentials.origin not in REGIONS:
        raise HTTPException(400, "Escolha uma região administrativa do DF para a partida.")
    profile = {"name": credentials.name, "origin": credentials.origin}
    origin = request.headers["origin"]
    result = await supabase(request, "POST", "/auth/v1/signup", json={**body, "data": {"bsbora_profile": profile}},
                            params={"redirect_to": f"{origin}/"})
    check_auth(result)
    data = result.json()
    return {"user": set_session(request, response, data) if data.get("access_token") else None}


@router.post("/login")
async def sign_in(request: Request, response: Response, credentials: Credentials):
    session = await password_session(request, **auth_body(credentials))
    return {"user": set_session(request, response, session)}


async def refresh(request: Request, response: Response) -> dict | None:
    token = request.cookies.get(REFRESH)
    if not token:
        return None
    result = await supabase(request, "POST", "/auth/v1/token", json={"refresh_token": token},
                            params={"grant_type": "refresh_token"})
    if result.status_code in {400, 401, 403}:
        clear_session(request, response)
        return None
    check_auth(result)
    return result.json()


@router.post("/session")
async def restore_session(request: Request, response: Response):
    access = request.cookies.get(ACCESS)
    if access:
        result = await supabase(request, "GET", "/auth/v1/user", token=access)
        if result.is_success:
            return {"user": account(result.json())}
        if result.status_code not in {401, 403}:
            check_auth(result)
    session = await refresh(request, response)
    return {"user": set_session(request, response, session) if session else None}


@router.post("/logout", status_code=204)
async def sign_out(request: Request, response: Response):
    try:
        access = request.cookies.get(ACCESS)
        if not access:
            session = await refresh(request, response)
            access = session and session["access_token"]
        if access:
            await supabase(request, "POST", "/auth/v1/logout", token=access, params={"scope": "local"})
    except HTTPException:
        # Apaga a sessão do navegador também quando o provedor estiver indisponível.
        pass
    clear_session(request, response)


def require_access(request: Request) -> str:
    access = request.cookies.get(ACCESS)
    if not access:
        raise HTTPException(401, "Sua sessão expirou. Entre novamente para continuar.")
    return access


def require_same_account(user: dict, user_id: UUID) -> None:
    if user["id"] != str(user_id):
        raise HTTPException(409, "A conta aberta mudou. Reabra o BsBora para continuar.")


async def account_for_change(request: Request, user_id: UUID) -> tuple[str, dict]:
    access = require_access(request)
    result = await supabase(request, "GET", "/auth/v1/user", token=access)
    if result.status_code in {401, 403}:
        raise HTTPException(401, "Sua sessão expirou. Entre novamente para continuar.")
    check_auth(result)
    user = result.json()
    require_same_account(user, user_id)
    return access, user


@router.post("/email")
async def change_email(request: Request, change: EmailChange):
    access, user = await account_for_change(request, change.user_id)
    email = change.email.lower()
    if email == user["email"].lower():
        raise HTTPException(400, "Informe um e-mail diferente do atual.")
    result = await supabase(request, "PUT", "/auth/v1/user", token=access, json={"email": email},
                            params={"redirect_to": f"{request.headers['origin']}/"})
    check_auth(result)
    return {"user": account(result.json())}


@router.post("/password")
async def change_password(request: Request, response: Response, change: PasswordChange):
    _, user = await account_for_change(request, change.user_id)
    current = change.current_password.get_secret_value()
    password = change.password.get_secret_value()
    validate_new_password(password)
    if current == password:
        raise HTTPException(400, "Escolha uma senha diferente da atual.")
    session = await password_session(request, user["email"], current, invalid_credentials="A senha atual está incorreta.")
    token = session["access_token"]
    try:
        require_same_account(session["user"], change.user_id)
        result = await supabase(request, "PUT", "/auth/v1/user", token=token,
                                json={"password": password, "current_password": current})
        check_auth(result)
    except HTTPException:
        with suppress(HTTPException):
            await supabase(request, "POST", "/auth/v1/logout", token=token, params={"scope": "local"})
        raise
    return {"user": set_session(request, response, {**session, "user": result.json()})}


def data_rows(result: httpx.Response) -> list[dict]:
    if result.status_code == 401:
        raise HTTPException(401, "Sua sessão expirou. Entre novamente para continuar.")
    if not result.is_success:
        raise HTTPException(503, "Não foi possível acessar os dados da sua conta. Tente novamente.")
    return result.json()


@router.get("/data")
async def load_data(request: Request, user_id: UUID, scope: Annotated[str, Query(pattern=SCOPE_PATTERN)],
                    after: Annotated[str | None, Query(pattern=KEY_PATTERN)] = None):
    access = require_access(request)
    params = {"user_id": f"eq.{user_id}", "scope": f"eq.{scope}", "select": "key,revision,value", "order": "key", "limit": "50"}
    if after:
        params["key"] = f"gt.{after}"
    rows = data_rows(await supabase(request, "GET", TABLE, token=access, params=params))
    return {"rows": rows, "next": rows[-1]["key"] if len(rows) == 50 else None}


@router.post("/data")
async def save_data(request: Request, change: AccountChange):
    access = require_access(request)
    identity = {"user_id": str(change.user_id), "scope": change.scope, "key": change.key}
    match = {key: f"eq.{value}" for key, value in identity.items()}
    payload = {"revision": str(change.revision), "value": change.value}
    headers = {"Prefer": "return=representation"}
    if change.previous:
        # Uma alteração em outro dispositivo não deve ser sobrescrita por uma página antiga.
        result = await supabase(request, "DELETE" if change.value is None else "PATCH", TABLE,
                                token=access, headers=headers,
                                params={**match, "revision": f"eq.{change.previous}", "select": "revision"},
                                **({"json": payload} if change.value is not None else {}))
    elif change.value is None:
        return {"revision": None}
    else:
        result = await supabase(request, "POST", TABLE, token=access, json={**identity, **payload},
                                headers={"Prefer": "resolution=ignore-duplicates,return=representation"},
                                params={"select": "revision"})
    if not data_rows(result):
        # Se a resposta se perdeu, a mesma operação pode ser reenviada com segurança.
        current = data_rows(await supabase(request, "GET", TABLE, token=access, params={**match, "select": "revision"}))
        if (change.value is None and current) or (change.value is not None and current != [{"revision": payload["revision"]}]):
            raise HTTPException(409, "Seus dados mudaram em outra sessão. Reabra o BsBora para carregar a versão atual.")
    return {"revision": None if change.value is None else payload["revision"]}
