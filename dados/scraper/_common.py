"""Utilitários compartilhados para os coletores de eventos de Brasília.

Centraliza contrato de colunas, cálculo de datas recorrentes em Brasília,
escrita atômica (CSV/JSON/métricas), upsert idempotente e despublicação lógica
(`publicado=false`) no Supabase.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import logging
import math
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

try:
    import httpx
except ImportError:
    httpx = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parents[2]
TZ_BRASILIA = ZoneInfo("America/Sao_Paulo")

COLUNAS_EVENTOS: list[str] = [
    "id_evento",
    "fonte",
    "nome_evento",
    "categoria",
    "data_inicio",
    "hora_inicio",
    "data_fim",
    "hora_fim",
    "dia_semana",
    "local_nome",
    "endereco",
    "bairro",
    "regiao_administrativa",
    "latitude",
    "longitude",
    "organizador",
    "gratuito",
    "preco_minimo",
    "imagem_url",
    "url_evento",
    "publicado",
    "hash_conteudo",
    "coletado_em",
    "origem_tipo",
    "verificado_em",
]

DIAS_SEMANA_PT: list[str] = [
    "segunda-feira",
    "terça-feira",
    "quarta-feira",
    "quinta-feira",
    "sexta-feira",
    "sábado",
    "domingo",
]

DIAS_SEMANA_MAP: dict[int, str] = {idx: nome for idx, nome in enumerate(DIAS_SEMANA_PT)}

COLUNAS_SUPABASE_VALIDAS: set[str] = {
    "id_evento",
    "fonte",
    "nome_evento",
    "categoria",
    "data_inicio",
    "hora_inicio",
    "data_fim",
    "hora_fim",
    "dia_semana",
    "local_nome",
    "endereco",
    "bairro",
    "regiao_administrativa",
    "latitude",
    "longitude",
    "organizador",
    "gratuito",
    "preco_minimo",
    "imagem_url",
    "url_evento",
    "publicado",
    "hash_conteudo",
    "coletado_em",
}

CAMPOS_SUPABASE_NULLABLE: set[str] = {
    "data_inicio",
    "hora_inicio",
    "data_fim",
    "hora_fim",
    "dia_semana",
    "endereco",
    "bairro",
    "organizador",
    "imagem_url",
}

DF_LAT_MIN, DF_LAT_MAX = -16.5, -15.3
DF_LON_MIN, DF_LON_MAX = -48.5, -47.1


def validar_coordenadas_df(lat: Any, lon: Any) -> tuple[float | None, float | None]:
    """Valida coordenadas na caixa do DF; ausência dupla explícita retorna (None, None)."""
    if lat is None or lon is None:
        return None, None
    try:
        lat_f, lon_f = float(lat), float(lon)
    except (TypeError, ValueError):
        return None, None
    if not (math.isfinite(lat_f) and math.isfinite(lon_f)):
        return None, None
    if not (DF_LAT_MIN <= lat_f <= DF_LAT_MAX and DF_LON_MIN <= lon_f <= DF_LON_MAX):
        return None, None
    return lat_f, lon_f


def validar_url_http(url: Any) -> str | None:
    """Aceita apenas URLs http:// ou https:// com host válido."""
    if not url or not isinstance(url, str):
        return None
    limpa = url.strip()
    parsed = urlparse(limpa)
    if parsed.scheme.lower() in {"http", "https"} and parsed.netloc:
        return limpa
    return None


def validar_lote_antes_upsert(
    registros: list[dict[str, Any]],
    *,
    modo: str = "eventos",
    hoje_iso: str | None = None,
) -> tuple[list[dict[str, Any]], int]:
    """Aplica Data Quality Gate antes do upsert no Supabase, retornando `(validos, descartados)`."""
    hoje = hoje_iso or datetime.now(TZ_BRASILIA).date().isoformat()
    validos: list[dict[str, Any]] = []
    descartados = 0

    for ev in registros:
        if not isinstance(ev, dict):
            descartados += 1
            continue
        id_ev = str(ev.get("id_evento") or "").strip()
        nome = str(ev.get("nome_evento") or "").strip()
        if not id_ev or not nome:
            descartados += 1
            continue

        try:
            from backend.security import reject_injection

            textos_auditoria = {
                k: str(ev[k])
                for k in ("nome_evento", "descricao", "local_nome", "endereco", "organizador")
                if ev.get(k)
            }
            if textos_auditoria:
                reject_injection(textos_auditoria, source="catalog")
        except Exception as exc:
            if type(exc).__name__ == "AssistantError":
                descartados += 1
                continue

        if modo == "eventos":
            d_fim = str(ev.get("data_fim") or "")[:10]
            d_ini = str(ev.get("data_inicio") or "")[:10]
            ref_data = d_fim or d_ini
            if ref_data and ref_data < hoje:
                descartados += 1
                continue

        preco = ev.get("preco_minimo")
        if preco is not None:
            try:
                preco_f = float(preco)
            except (TypeError, ValueError):
                descartados += 1
                continue
            if preco_f < 0 or (ev.get("gratuito") is True and preco_f > 0):
                descartados += 1
                continue

        url_ev = ev.get("url_evento")
        if url_ev and validar_url_http(url_ev) is None:
            descartados += 1
            continue

        item = dict(ev)
        if item.get("imagem_url") and validar_url_http(item.get("imagem_url")) is None:
            item["imagem_url"] = None

        lat, lon = item.get("latitude"), item.get("longitude")
        if lat is not None or lon is not None:
            lat_v, lon_v = validar_coordenadas_df(lat, lon)
            if lat_v is None:
                descartados += 1
                continue
            item["latitude"], item["longitude"] = lat_v, lon_v

        validos.append(item)

    return validos, descartados


def fetch_com_retry(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: float = 15.0,
    tentativas: int = 3,
    backoff: float = 1.0,
) -> httpx.Response:
    """Executa GET HTTP com retentativas e backoff exponencial simples para coletores."""
    if httpx is None:
        raise RuntimeError("httpx não disponível.")
    import time

    ultimo_erro: Exception | None = None
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        for tentativa in range(max(1, tentativas)):
            try:
                resp = client.get(url, headers=headers)
                resp.raise_for_status()
                return resp
            except Exception as exc:
                ultimo_erro = exc
                if tentativa + 1 < tentativas:
                    time.sleep(backoff * (tentativa + 1))
    raise RuntimeError(f"Falha ao acessar {url} após {tentativas} tentativa(s): {ultimo_erro}")


def carregar_env(caminho_env: Path | None = None) -> None:
    """Carrega variáveis de ambiente de `backend/.env` sem sobrescrever o ambiente atual."""
    alvo = caminho_env or (ROOT / "backend" / ".env")
    if not alvo.is_file():
        return
    try:
        from dotenv import load_dotenv

        load_dotenv(alvo)
    except ImportError:
        try:
            with open(alvo, "r", encoding="utf-8") as f:
                for linha in f:
                    linha = linha.strip()
                    if linha and not linha.startswith("#") and "=" in linha:
                        k, _, v = linha.partition("=")
                        k = k.strip()
                        v = v.strip().strip("'\"")
                        if k and k not in os.environ:
                            os.environ[k] = v
        except OSError:
            pass


def configurar_stdio_utf8() -> None:
    """Garante saída UTF-8 em stdout/stderr quando suportado."""
    import sys

    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass


def calcular_proximo_dia_semana(
    dia_alvo: int,
    semanas_a_frente: int = 0,
    ref_date: datetime | None = None,
) -> datetime:
    """Calcula a próxima ocorrência de `dia_alvo` (0=segunda, 6=domingo) em Brasília."""
    base = ref_date or datetime.now(TZ_BRASILIA)
    dias_ate_alvo = (dia_alvo - base.weekday()) % 7
    if dias_ate_alvo == 0 and semanas_a_frente > 0:
        dias_ate_alvo = 7 * semanas_a_frente
    elif dias_ate_alvo > 0:
        dias_ate_alvo += 7 * semanas_a_frente

    data_result = base.date() + timedelta(days=dias_ate_alvo)
    return datetime(data_result.year, data_result.month, data_result.day, tzinfo=TZ_BRASILIA)


def gerar_hash_conteudo(
    registro: dict[str, Any],
    campos: tuple[str, ...] = ("fonte", "id_evento", "nome_evento", "data_inicio", "local_nome"),
) -> str:
    """Gera hash SHA-256 determinístico (16 chars) para idempotência."""
    chave = "|".join(str(registro.get(campo, "")) for campo in campos)
    return hashlib.sha256(chave.encode("utf-8")).hexdigest()[:16]


def escrever_atomico(caminho: Path, conteudo: str) -> None:
    """Grava arquivo de forma atômica usando arquivo temporário + replace."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temp = caminho.with_suffix(f"{caminho.suffix}.tmp.{os.getpid()}")
    try:
        with open(temp, "w", encoding="utf-8-sig" if caminho.suffix == ".csv" else "utf-8", newline="") as f:
            f.write(conteudo)
        temp.replace(caminho)
    except Exception:
        if temp.exists():
            temp.unlink(missing_ok=True)
        raise


def salvar_csv_eventos(eventos: list[dict[str, Any]], caminho: Path) -> Path:
    """Salva lista de eventos em CSV padronizado de forma atômica."""
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=COLUNAS_EVENTOS, extrasaction="ignore")
    writer.writeheader()
    for ev in eventos:
        writer.writerow(ev)
    escrever_atomico(caminho, output.getvalue())
    return caminho


def salvar_json_eventos(eventos: list[dict[str, Any]], caminho: Path) -> Path:
    """Salva lista de eventos em JSON de forma atômica."""
    conteudo = json.dumps(eventos, ensure_ascii=False, indent=2)
    escrever_atomico(caminho, conteudo)
    return caminho


def salvar_metricas_json(metricas: Any, caminho: Path) -> Path:
    """Salva objeto de métricas (com `.to_dict()` ou dict) em JSON atômico."""
    dados = metricas.to_dict() if hasattr(metricas, "to_dict") else metricas
    conteudo = json.dumps(dados, ensure_ascii=False, indent=2)
    escrever_atomico(caminho, conteudo)
    return caminho


def _obter_credenciais_supabase() -> tuple[str | None, str | None]:
    supabase_url = os.environ.get("SUPABASE_URL") or os.environ.get("VITE_SUPABASE_URL")
    supabase_key = (
        os.environ.get("SUPABASE_SECRET_KEY")
        or os.environ.get("SUPABASE_SERVICE_KEY")
        or os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
        or os.environ.get("SUPABASE_ANON_KEY")
        or os.environ.get("SUPABASE_PUBLISHABLE_KEY")
    )
    return supabase_url, supabase_key


def despublicar_eventos_vencidos_supabase(
    nome_tabela: str = "eventos_brasilia",
    hoje_iso: str | None = None,
    fontes_escopo: Iterable[str] | None = None,
    log: logging.Logger | None = None,
) -> int:
    """Marca como `publicado=false` registros expirados no Supabase sem usar DELETE."""
    supabase_url, supabase_key = _obter_credenciais_supabase()
    if not supabase_url or not supabase_key or httpx is None:
        return 0

    hoje = hoje_iso or datetime.now(TZ_BRASILIA).date().isoformat()
    filtro_fonte = ""
    if fontes_escopo:
        fontes_limpas = [f.strip() for f in fontes_escopo if f and f.strip()]
        if fontes_limpas:
            filtro_fonte = f"&fonte=in.({','.join(fontes_limpas)})"

    endpoint = (
        f"{supabase_url.rstrip('/')}/rest/v1/{nome_tabela}"
        f"?or=(data_fim.lt.{hoje},and(data_fim.is.null,data_inicio.lt.{hoje}))"
        f"&publicado=eq.true{filtro_fonte}"
    )
    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }

    active_logger = log or logging.getLogger(__name__)
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.patch(endpoint, headers=headers, json={"publicado": False})
            if resp.status_code in (200, 204):
                if resp.status_code == 200:
                    itens = resp.json()
                    if isinstance(itens, list):
                        return len(itens)
                return 0
            if resp.status_code != 404:
                active_logger.warning("Erro ao despublicar vencidos no Supabase (%s): %s", resp.status_code, resp.text[:200])
    except Exception as exc:
        active_logger.warning("Exceção ao despublicar vencidos no Supabase: %s", exc)
    return 0


def reconciliar_eventos_obsoletos_supabase(
    nome_tabela: str = "eventos_brasilia",
    dias_obsolescencia: int = 1,
    ref_datetime: datetime | None = None,
    fontes_escopo: Iterable[str] | None = None,
    log: logging.Logger | None = None,
) -> int:
    """Despublica (`publicado=false`) registros que não são recoletados há mais de `dias_obsolescencia` dias."""
    supabase_url, supabase_key = _obter_credenciais_supabase()
    if not supabase_url or not supabase_key or httpx is None:
        return 0

    agora = ref_datetime or datetime.now(TZ_BRASILIA)
    limite_iso = (agora - timedelta(days=max(1, dias_obsolescencia))).isoformat(timespec="seconds")
    filtro_fonte = ""
    if fontes_escopo:
        fontes_limpas = [f.strip() for f in fontes_escopo if f and f.strip()]
        if fontes_limpas:
            filtro_fonte = f"&fonte=in.({','.join(fontes_limpas)})"

    endpoint = (
        f"{supabase_url.rstrip('/')}/rest/v1/{nome_tabela}"
        f"?coletado_em=lt.{limite_iso}&publicado=eq.true{filtro_fonte}"
    )
    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }

    active_logger = log or logging.getLogger(__name__)
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.patch(endpoint, headers=headers, json={"publicado": False})
            if resp.status_code in (200, 204):
                if resp.status_code == 200:
                    itens = resp.json()
                    if isinstance(itens, list):
                        return len(itens)
                return 0
            if resp.status_code != 404:
                active_logger.warning("Erro ao reconciliar obsoletos no Supabase (%s): %s", resp.status_code, resp.text[:200])
    except Exception as exc:
        active_logger.warning("Exceção ao reconciliar obsoletos no Supabase: %s", exc)
    return 0


def sincronizar_supabase_eventos(
    eventos: list[dict[str, Any]],
    nome_tabela: str = "eventos_brasilia",
    lote_tamanho: int = 50,
    despublicar_vencidos: bool = True,
    fontes_escopo: Iterable[str] | None = None,
    hoje_iso: str | None = None,
    log: logging.Logger | None = None,
) -> int:
    """Upsert idempotente no Supabase seguido de despublicação lógica de vencidos."""
    if not eventos:
        return 0
    supabase_url, supabase_key = _obter_credenciais_supabase()
    if not supabase_url or not supabase_key or httpx is None:
        return 0

    endpoint = f"{supabase_url.rstrip('/')}/rest/v1/{nome_tabela}?on_conflict=id_evento"
    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates",
    }

    preparados_validos, descartados_gate = validar_lote_antes_upsert(
        eventos,
        modo="eventos" if hoje_iso else "sync",
        hoje_iso=hoje_iso,
    )
    active_logger = log or logging.getLogger(__name__)
    if descartados_gate:
        active_logger.info("Quality Gate descartou %d registro(s) antes do upsert.", descartados_gate)
    if not preparados_validos:
        return 0

    preparados = []
    for ev in preparados_validos:
        p = {k: v for k, v in ev.items() if k in COLUNAS_SUPABASE_VALIDAS}
        for campo in CAMPOS_SUPABASE_NULLABLE:
            if p.get(campo) == "":
                p[campo] = None
        preparados.append(p)

    total_sincronizados = 0
    with httpx.Client(timeout=15.0) as client:
        for i in range(0, len(preparados), lote_tamanho):
            lote = preparados[i : i + lote_tamanho]
            try:
                resp = client.post(endpoint, json=lote, headers=headers)
                if resp.status_code in (200, 201):
                    total_sincronizados += len(lote)
                else:
                    active_logger.warning("Erro Supabase (%s): %s", resp.status_code, resp.text[:200])
            except Exception as exc:
                active_logger.warning("Exceção Supabase: %s", exc)
                break

    if despublicar_vencidos:
        fontes_efetivas = fontes_escopo or sorted({str(ev.get("fonte", "")).strip() for ev in eventos if ev.get("fonte")})
        despublicar_eventos_vencidos_supabase(
            nome_tabela=nome_tabela,
            hoje_iso=hoje_iso,
            fontes_escopo=fontes_efetivas,
            log=active_logger,
        )

    return total_sincronizados

