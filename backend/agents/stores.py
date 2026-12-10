"""Módulo de Consulta de Lojas e Funcionamento Comercial — BSBora.

Combina:
1. Análise determinística interna do catálogo BSBora (horários cadastrados de feiras,
   mercados, artesanato e pontos comerciais no DF).
2. Geração dinâmica de Universal Deep Links do Google Maps para navegação,
   rotas e descoberta de lojas abertas no entorno em tempo real (100% gratuito e sem API Key).
"""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path
import re
import unicodedata
import urllib.parse
from datetime import datetime, time
from time import monotonic
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from backend.agents.contracts import StoreCheckRequest, StoreCheckResponse
from backend.agents.weather import normalize_ra_name
from backend.config import Settings

TZ_BRASILIA = ZoneInfo("America/Sao_Paulo")

WEEKDAYS_PT = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
WEEKDAYS_MAP = {
    "seg": 0, "segunda": 0, "segunda-feira": 0, "mo": 0,
    "ter": 1, "terca": 1, "terça": 1, "terça-feira": 1, "tu": 1,
    "qua": 2, "quarta": 2, "quarta-feira": 2, "we": 2,
    "qui": 3, "quinta": 3, "quinta-feira": 3, "th": 3,
    "sex": 4, "sexta": 4, "sexta-feira": 4, "fr": 4,
    "sab": 5, "sabado": 5, "sábado": 5, "sa": 5,
    "dom": 6, "domingo": 6, "su": 6,
}

DIAS_AVISO_COLETA_ANTIGA = 14
_CATALOG_CACHE: list[dict[str, Any]] | None = None
_CATALOG_CACHE_AT: float = 0.0
_CATALOG_CACHE_TTL_SECONDS: float = 300.0


def normalize_text(text: str | None) -> str:
    """Remove acentuação, caracteres especiais e converte para minúsculas."""
    if not text:
        return ""
    norm = unicodedata.normalize("NFKD", str(text).lower())
    clean = "".join(c for c in norm if not unicodedata.combining(c))
    return clean.replace("—", "-").replace("–", "-").strip()


def parse_time_str(time_str: str) -> time | None:
    """Converte trechos como '9h', '18h45', '09:00', '18:00' para objeto datetime.time."""
    m = re.search(r"(\d{1,2})(?:h(\d{2})?|:(\d{2}))?", time_str.strip())
    if not m:
        return None
    hour = int(m.group(1))
    minute = int(m.group(2) or m.group(3) or 0)
    if 0 <= hour <= 23 and 0 <= minute <= 59:
        return time(hour, minute)
    return None


def _extrair_clausula_horario(clause: str) -> tuple[set[int], bool, list[time]]:
    """Extrai conjunto de dias, flag de fechado e lista de horários de uma cláusula."""
    cl_norm = normalize_text(clause)
    dias: set[int] = set()

    if "diariamente" in cl_norm or "todos os dias" in cl_norm or "abre diariamente" in cl_norm:
        dias = set(range(7))
    elif "fim de semana" in cl_norm or "fins de semana" in cl_norm:
        dias = {5, 6}
    else:
        m_range = re.search(
            r"\b(seg(?:unda)?|ter(?:ca)?|qua(?:rta)?|qui(?:nta)?|sex(?:ta)?|sab(?:ado)?|dom(?:ingo)?|mo|tu|we|th|fr|sa|su)\b"
            r"(?:\s+a\s+|\s*-\s*)"
            r"\b(seg(?:unda)?|ter(?:ca)?|qua(?:rta)?|qui(?:nta)?|sex(?:ta)?|sab(?:ado)?|dom(?:ingo)?|mo|tu|we|th|fr|sa|su)\b",
            cl_norm,
        )
        if m_range:
            d_ini = WEEKDAYS_MAP[m_range.group(1)[:3] if len(m_range.group(1)) > 2 else m_range.group(1)]
            d_fim = WEEKDAYS_MAP[m_range.group(2)[:3] if len(m_range.group(2)) > 2 else m_range.group(2)]
            if d_ini <= d_fim:
                dias = set(range(d_ini, d_fim + 1))
            else:
                dias = set(range(d_ini, 7)) | set(range(0, d_fim + 1))
        else:
            for k, v in WEEKDAYS_MAP.items():
                if re.search(r"\b" + k + r"\b", cl_norm):
                    dias.add(v)

    is_off = bool(re.search(r"\b(off|closed|fechado)\b", cl_norm))
    matches = [m.group(1) for m in re.finditer(r"(\d{1,2}(?:h\d{2}|:\d{2}|h))", cl_norm)]
    times: list[time] = []
    for m in matches:
        if m == "24:00":
            times.append(time(23, 59))
        else:
            pt = parse_time_str(m)
            if pt is not None:
                times.append(pt)
    return dias, is_off, times


def verificar_funcionamento(
    horarios_texto: str | None,
    data_hora: datetime | None = None,
) -> dict[str, Any]:
    """
    Avalia deterministicamente se um horário de funcionamento informado
    está aberto no momento especificado (por padrão, hora atual de Brasília).
    """
    if data_hora is None:
        data_hora = datetime.now(TZ_BRASILIA)
    elif data_hora.tzinfo is None:
        data_hora = data_hora.replace(tzinfo=TZ_BRASILIA)

    if not horarios_texto or not str(horarios_texto).strip():
        return {
            "status": "desconhecido",
            "aberto_agora": None,
            "mensagem": "Horário de funcionamento não informado no cadastro.",
            "horario_cadastrado": None,
        }

    texto = str(horarios_texto).strip()
    texto_l = normalize_text(texto)

    # 1. Caso 24 horas
    if "24h" in texto_l or "24 horas" in texto_l or "24/7" in texto_l:
        return {
            "status": "aberto",
            "aberto_agora": True,
            "mensagem": "Aberto 24 horas por dia.",
            "horario_cadastrado": texto,
        }

    # 2. Caso de agendamento ou reserva prévia
    if any(k in texto_l for k in ["agendamento", "reserva", "mediante agendamento", "com reserva"]):
        return {
            "status": "agendamento",
            "aberto_agora": None,
            "mensagem": f"Funcionamento sob demanda: {texto}. Recomenda-se contato prévio.",
            "horario_cadastrado": texto,
        }

    dia_semana = data_hora.weekday()  # 0 = segunda, 6 = domingo
    dia_anterior = (dia_semana - 1) % 7
    hora_atual = data_hora.time()

    clausulas_raw = [c.strip() for c in re.split(r"[;\n]", texto) if c.strip()]
    clausulas = [_extrair_clausula_horario(c) for c in clausulas_raw]

    # 3. Turno estendido do dia anterior que cruza a meia-noite (ex.: Fr 18:00-02:00 no sábado à 01h)
    for dias, is_off, times in clausulas:
        if dia_anterior in dias and not is_off and len(times) >= 2:
            t_ini, t_fim = times[0], times[1]
            if t_ini > t_fim and hora_atual <= t_fim:
                return {
                    "status": "aberto",
                    "aberto_agora": True,
                    "mensagem": f"Aberto agora! Funciona hoje até às {t_fim.strftime('%H:%M')}.",
                    "horario_cadastrado": texto,
                }

    # 4. Cláusulas do dia atual
    for dias, is_off, times in clausulas:
        if dia_semana in dias:
            if is_off:
                dia_nome = WEEKDAYS_PT[dia_semana]
                return {
                    "status": "fechado",
                    "aberto_agora": False,
                    "mensagem": f"Fechado às {dia_nome}s. Horário habitual: {texto}.",
                    "horario_cadastrado": texto,
                }

            if len(times) >= 2:
                t_ini, t_fim = times[0], times[1]
                # Para faixas que cruzam a meia-noite (ex.: 18:00-02:00), no dia de abertura só abre a partir de t_ini.
                aberto = (t_ini <= hora_atual <= t_fim) if t_ini <= t_fim else (hora_atual >= t_ini)
                if aberto:
                    return {
                        "status": "aberto",
                        "aberto_agora": True,
                        "mensagem": f"Aberto agora! Funciona hoje até às {t_fim.strftime('%H:%M')}.",
                        "horario_cadastrado": texto,
                    }
                elif hora_atual < t_ini:
                    return {
                        "status": "fechado",
                        "aberto_agora": False,
                        "mensagem": f"Fechado no momento. Abre hoje às {t_ini.strftime('%H:%M')}.",
                        "horario_cadastrado": texto,
                    }
                else:
                    return {
                        "status": "fechado",
                        "aberto_agora": False,
                        "mensagem": f"Fechado no momento. Encerrou hoje às {t_fim.strftime('%H:%M')}.",
                        "horario_cadastrado": texto,
                    }
            elif len(times) == 1:
                return {
                    "status": "aberto",
                    "aberto_agora": True,
                    "mensagem": f"Aberto hoje a partir das {times[0].strftime('%H:%M')}.",
                    "horario_cadastrado": texto,
                }

    # Se o dia atual não está nos dias de atendimento
    dia_nome = WEEKDAYS_PT[dia_semana]
    return {
        "status": "fechado",
        "aberto_agora": False,
        "mensagem": f"Fechado às {dia_nome}s. Horário habitual: {texto}.",
        "horario_cadastrado": texto,
    }


def gerar_links_google_maps(
    termo: str,
    regiao_administrativa: str | None = None,
    categoria: str = "lojas e comercio",
) -> dict[str, str]:
    """
    Gera URLs universais do Google Maps para busca direta, comércios no entorno
    e rotas de navegação (compatível com web e celulares, sem chave de API).
    """
    termo_limpo = termo.strip()
    ra_str = f", {regiao_administrativa}" if regiao_administrativa else ""

    query_local = f"{termo_limpo}{ra_str}, Brasília - DF"
    query_lojas = f"{categoria} abertos perto de {termo_limpo}{ra_str}, Brasília - DF"

    url_local = f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(query_local)}"
    url_lojas = f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(query_lojas)}"
    url_rota = f"https://www.google.com/maps/dir/?api=1&destination={urllib.parse.quote(query_local)}"

    return {
        "maps_local": url_local,
        "maps_lojas_entorno": url_lojas,
        "maps_como_chegar": url_rota,
    }


def _carregar_catalogo_de_csv(caminho_csv: Path) -> list[dict[str, Any]]:
    """Carrega locais fixos versionados do CSV de catálogo como fallback resiliente."""
    if not caminho_csv.is_file():
        return []

    documentos: list[dict[str, Any]] = []
    try:
        with open(caminho_csv, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                nome = (row.get("nome") or "").strip()
                if not nome:
                    continue
                documentos.append(
                    {
                        "title": nome,
                        "metadata": {
                            "codigo": (row.get("id_passeio") or row.get("codigo") or "").strip(),
                            "nome": nome,
                            "regiao_administrativa": (row.get("regiao_administrativa") or "").strip(),
                            "endereco": (row.get("endereco") or "").strip(),
                            "horarios": (row.get("horarios") or "").strip(),
                            "categoria": (row.get("categoria") or "").strip(),
                        },
                    }
                )
    except Exception:
        return []

    return documentos


def _supabase_osm_credentials() -> tuple[str, str] | None:
    """Resolve URL e chave pública/serviço para consultar `locais_osm`."""
    supabase_url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    supabase_key = (
        os.environ.get("SUPABASE_PUBLISHABLE_KEY")
        or os.environ.get("SUPABASE_ANON_KEY")
        or os.environ.get("SUPABASE_SERVICE_KEY")
        or ""
    )
    if not supabase_url or not supabase_key:
        try:
            settings = Settings.from_env()
            supabase_url = settings.supabase_url
            supabase_key = settings.supabase_publishable_key
        except Exception:
            return None
    if not supabase_url or not supabase_key:
        return None
    return supabase_url, supabase_key


def _carregar_catalogo_osm_supabase() -> list[dict[str, Any]] | None:
    """Consulta locais permanentes publicados na tabela `locais_osm` do Supabase com paginação."""
    creds = _supabase_osm_credentials()
    if not creds:
        return None
    supabase_url, supabase_key = creds
    todos: list[dict[str, Any]] = []
    page_size = 1000
    offset = 0
    try:
        while offset < 20000:
            resp = httpx.get(
                f"{supabase_url}/rest/v1/locais_osm",
                params={
                    "select": "id_evento,nome_evento,categoria,categoria_grupo,subcategoria,cuisine,horario_funcionamento,regiao_administrativa,endereco,latitude,longitude,coletado_em",
                    "publicado": "eq.true",
                    "order": "id_evento.asc",
                    "limit": str(page_size),
                    "offset": str(offset),
                },
                headers={"apikey": supabase_key, "Authorization": f"Bearer {supabase_key}"},
                timeout=6.0,
            )
            if resp.status_code != 200:
                return None
            dados = resp.json()
            if not isinstance(dados, list):
                return None
            todos.extend(ev for ev in dados if isinstance(ev, dict))
            if len(dados) < page_size:
                break
            offset += len(dados)
        return todos
    except Exception:
        return None


async def _carregar_catalogo_osm_supabase_async(client: httpx.AsyncClient) -> list[dict[str, Any]] | None:
    """Versão assíncrona usando `httpx.AsyncClient` compartilhado para rotas FastAPI."""
    from ..errors import AssistantError
    from ..supabase_client import paginar_tabela_supabase

    creds = _supabase_osm_credentials()
    if not creds:
        return None
    supabase_url, supabase_key = creds
    try:
        return await paginar_tabela_supabase(
            client,
            supabase_url=supabase_url,
            supabase_key=supabase_key,
            tabela="locais_osm",
            params={
                "select": "id_evento,nome_evento,categoria,categoria_grupo,subcategoria,cuisine,horario_funcionamento,regiao_administrativa,endereco,latitude,longitude,coletado_em",
                "publicado": "eq.true",
                "order": "id_evento.asc",
            },
            page_size=1000,
            timeout=6.0,
            max_registros=20000,
        )
    except (AssistantError, httpx.HTTPError, ValueError):
        return None
    except Exception:
        return None


def _carregar_catalogo_osm(
    raiz: Path,
    *,
    status_out: dict[str, bool] | None = None,
    itens_supa_override: list[dict[str, Any]] | None = None,
    supa_resolvido: bool = False,
) -> list[dict[str, Any]]:
    """Carrega estabelecimentos do OpenStreetMap priorizando `locais_osm` no Supabase com fallback local."""
    itens_supa = itens_supa_override if supa_resolvido else _carregar_catalogo_osm_supabase()
    supabase_ok = isinstance(itens_supa, list) and len(itens_supa) > 0
    if status_out is not None:
        status_out["supabase_ok"] = supabase_ok
    itens: list[dict[str, Any]] = list(itens_supa) if supabase_ok else []
    agrupado = raiz / "dados" / "scraper" / "osm_por_categoria.json"
    plano = raiz / "dados" / "scraper" / "eventos_osm_brasilia.json"

    if not itens and agrupado.is_file():
        try:
            dados = json.loads(agrupado.read_text(encoding="utf-8"))
            categorias = dados.get("categorias") if isinstance(dados, dict) else None
            if isinstance(categorias, dict):
                for grupo, subs in categorias.items():
                    if not isinstance(subs, dict):
                        continue
                    for sub, lista in subs.items():
                        if isinstance(lista, list):
                            for ev in lista:
                                if isinstance(ev, dict):
                                    ev.setdefault("categoria_grupo", grupo)
                                    ev.setdefault("subcategoria", sub)
                                    itens.append(ev)
        except Exception:
            itens = []

    if not itens and plano.is_file():
        try:
            dados = json.loads(plano.read_text(encoding="utf-8"))
            if isinstance(dados, list):
                itens = [ev for ev in dados if isinstance(ev, dict)]
        except Exception:
            itens = []

    documentos: list[dict[str, Any]] = []
    for ev in itens:
        nome = str(ev.get("nome_evento") or ev.get("local_nome") or "").strip()
        if not nome:
            continue
        grp = str(ev.get("categoria_grupo") or "").strip()
        sub = str(ev.get("subcategoria") or "").strip()
        if not grp or not sub:
            from dados.scraper.osm_overpass_locais import _classificar_snapshot_legado

            grp_inf, sub_inf = _classificar_snapshot_legado(ev)
            grp = grp or grp_inf
            sub = sub or sub_inf
        documentos.append(
            {
                "title": nome,
                "metadata": {
                    "codigo": str(ev.get("id_evento") or "").strip(),
                    "nome": nome,
                    "regiao_administrativa": str(ev.get("regiao_administrativa") or "").strip(),
                    "endereco": str(ev.get("endereco") or "").strip(),
                    "horarios": str(ev.get("horario_funcionamento") or "").strip(),
                    "categoria": str(ev.get("categoria") or "").strip(),
                    "categoria_grupo": grp,
                    "subcategoria": sub,
                    "cuisine": str(ev.get("cuisine") or "").strip(),
                    "latitude": ev.get("latitude"),
                    "longitude": ev.get("longitude"),
                    "coletado_em": str(ev.get("coletado_em") or "").strip(),
                },
            }
        )
    return documentos


def _montar_catalogo_completo(
    raiz: Path,
    vetores_path: Path,
    csv_path: Path,
    *,
    usar_cache: bool,
    incluir_osm: bool,
    itens_supa_override: list[dict[str, Any]] | None = None,
    supa_resolvido: bool = False,
) -> list[dict[str, Any]]:
    global _CATALOG_CACHE, _CATALOG_CACHE_AT
    documentos: list[dict[str, Any]] = []
    if vetores_path.exists():
        try:
            with open(vetores_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                documentos = data.get("documents", []) or []
        except Exception:
            documentos = []

    csv_docs = _carregar_catalogo_de_csv(csv_path)
    if not documentos:
        documentos = csv_docs
    elif csv_docs:
        codigos_existentes = {
            str(doc.get("metadata", {}).get("codigo") or doc.get("id") or "").strip().upper()
            for doc in documentos
        }
        for doc in csv_docs:
            cod = str(doc.get("metadata", {}).get("codigo") or doc.get("id") or "").strip().upper()
            if cod and cod not in codigos_existentes:
                documentos.append(doc)
                codigos_existentes.add(cod)

    osm_status: dict[str, bool] = {"supabase_ok": False}
    if incluir_osm:
        osm_docs = _carregar_catalogo_osm(
            raiz,
            status_out=osm_status,
            itens_supa_override=itens_supa_override,
            supa_resolvido=supa_resolvido,
        )
        if osm_docs:
            codigos_existentes = {
                str(doc.get("metadata", {}).get("codigo") or doc.get("id") or "").strip().upper()
                for doc in documentos
            }
            for doc in osm_docs:
                cod = str(doc.get("metadata", {}).get("codigo") or "").strip().upper()
                if cod and cod not in codigos_existentes:
                    documentos.append(doc)
                    codigos_existentes.add(cod)

    if usar_cache and incluir_osm:
        if osm_status["supabase_ok"]:
            _CATALOG_CACHE = documentos
            _CATALOG_CACHE_AT = monotonic()
        else:
            _CATALOG_CACHE = None
            _CATALOG_CACHE_AT = 0.0

    return documentos


def carregar_catalogo_passeios(
    caminho_vetores: Path | None = None,
    caminho_csv: Path | None = None,
    usar_cache: bool = True,
) -> list[dict[str, Any]]:
    """Carrega o catálogo de passeios a partir de dados/busca/vetores.json com fallback para CSV e locais OSM."""
    agora = monotonic()
    if (
        usar_cache
        and caminho_vetores is None
        and caminho_csv is None
        and _CATALOG_CACHE is not None
        and (agora - _CATALOG_CACHE_AT) < _CATALOG_CACHE_TTL_SECONDS
    ):
        return _CATALOG_CACHE

    raiz = Path(__file__).resolve().parents[2]
    vetores_path = caminho_vetores if caminho_vetores is not None else raiz / "dados" / "busca" / "vetores.json"
    csv_path = (
        caminho_csv
        if caminho_csv is not None
        else raiz / "dados" / "catalogo" / "locais-fixos" / "catalogo_locais_fixos.csv"
    )
    return _montar_catalogo_completo(
        raiz, vetores_path, csv_path,
        usar_cache=usar_cache,
        incluir_osm=(caminho_vetores is None and caminho_csv is None),
    )


async def carregar_catalogo_passeios_async(
    client: httpx.AsyncClient,
    *,
    usar_cache: bool = True,
) -> list[dict[str, Any]]:
    """Versão assíncrona para rotas FastAPI usando `httpx.AsyncClient` sem bloquear o event loop."""
    agora = monotonic()
    if usar_cache and _CATALOG_CACHE is not None and (agora - _CATALOG_CACHE_AT) < _CATALOG_CACHE_TTL_SECONDS:
        return _CATALOG_CACHE
    raiz = Path(__file__).resolve().parents[2]
    vetores_path = raiz / "dados" / "busca" / "vetores.json"
    csv_path = raiz / "dados" / "catalogo" / "locais-fixos" / "catalogo_locais_fixos.csv"
    itens_supa = await _carregar_catalogo_osm_supabase_async(client)
    return _montar_catalogo_completo(
        raiz, vetores_path, csv_path,
        usar_cache=usar_cache,
        incluir_osm=True,
        itens_supa_override=itens_supa,
        supa_resolvido=True,
    )


# Coletas automáticas do OpenStreetMap: "OSM-" (osm_overpass_locais.py) e "OVR-" (snapshot
# Overpass já gravado em locais_osm). As etapas de correspondência aproximada usam só o
# catálogo curado; com milhares de estabelecimentos, elas geram falsos positivos (#146).
_PREFIXOS_OSM = ("OSM-", "OVR-")

_RAS_DF = frozenset({
    "plano piloto", "aguas claras", "taguatinga", "guara", "ceilandia", "samambaia", "gama",
    "sobradinho", "sobradinho ii", "planaltina", "lago sul", "lago norte", "sudoeste",
    "nucleo bandeirante", "vicente pires", "brazlandia", "paranoa", "recanto das emas",
    "riacho fundo", "santa maria", "sao sebastiao", "jardim botanico", "itapoa", "varjao",
})

# Palavras que só indicam onde fica, não o que é: não provam que dois nomes são o mesmo lugar.
_PALAVRAS_LOCALIZACAO = frozenset(
    {palavra for ra in _RAS_DF for palavra in ra.split()}
    | {"norte", "sul", "leste", "oeste", "asa", "setor", "quadra", "centro", "df", "brasilia",
       "perto", "proximo", "regiao", "bairro", "ii"}
)

# Categoria pedida no termo -> subcategorias compatíveis do catálogo OSM.
_CATEGORIAS_DO_TERMO: dict[str, frozenset[str]] = {
    "padaria": frozenset({"padaria"}),
    "padarias": frozenset({"padaria"}),
    "panificadora": frozenset({"padaria"}),
    "farmacia": frozenset({"farmacia"}),
    "farmacias": frozenset({"farmacia"}),
    "drogaria": frozenset({"farmacia"}),
    "academia": frozenset({"academia_lazer"}),
    "academias": frozenset({"academia_lazer"}),
    "restaurante": frozenset({"restaurante"}),
    "restaurantes": frozenset({"restaurante"}),
    "pizzaria": frozenset({"pizzaria"}),
    "sorveteria": frozenset({"sorveteria"}),
    "cafeteria": frozenset({"cafeteria"}),
    "lanchonete": frozenset({"fast_food"}),
    "mercado": frozenset({"mercado_alimentos"}),
    "supermercado": frozenset({"mercado_alimentos"}),
    "bar": frozenset({"bar", "vida_noturna"}),
    "bares": frozenset({"bar", "vida_noturna"}),
    "petshop": frozenset({"pet_shop"}),
    "shopping": frozenset({"shopping"}),
    "cinema": frozenset({"cinema"}),
    "teatro": frozenset({"teatro"}),
    "museu": frozenset({"museu", "museu_galeria"}),
}


def _eh_osm(meta: dict[str, Any]) -> bool:
    return str(meta.get("codigo", "")).startswith(_PREFIXOS_OSM)


def _categorias_pedidas(termo_norm: str) -> dict[str, frozenset[str]]:
    """Palavras de categoria presentes no termo (ex.: {"padaria": {"padaria"}})."""
    return {p: _CATEGORIAS_DO_TERMO[p] for p in termo_norm.split() if p in _CATEGORIAS_DO_TERMO}


def _categoria_compativel(doc: dict[str, Any], pedidas: dict[str, frozenset[str]]) -> bool:
    """Sem categoria no termo, tudo é compatível. Com categoria, o local precisa ter uma
    subcategoria compatível ou trazer a palavra no próprio nome (ex.: "Museu Nacional")."""
    if not pedidas:
        return True
    meta = doc.get("metadata", {})
    sub = normalize_text(meta.get("subcategoria", "")).replace(" ", "_")
    palavras_nome = set(normalize_text(meta.get("nome", "")).split()) | set(normalize_text(doc.get("title", "")).split())
    return any(sub in subs or palavra in palavras_nome for palavra, subs in pedidas.items())


def _contem_palavras(texto: str, trecho: str) -> bool:
    """`trecho` aparece em `texto` como palavras inteiras ("farm" não casa com "farmacia")."""
    return f" {trecho} " in f" {texto} "


def buscar_local_catalogo(
    termo: str,
    catalogo: list[dict[str, Any]] | None = None,
    regiao_administrativa: str | None = None,
    categoria_grupo: str | None = None,
    subcategoria: str | None = None,
) -> dict[str, Any] | None:
    """Busca um local no catálogo por nome, código, subcategoria/grupo ou termos-chave normalizados."""
    if catalogo is None:
        catalogo = carregar_catalogo_passeios()

    termo_norm = normalize_text(termo)
    if not termo_norm:
        return None

    ra_norm = normalize_text(regiao_administrativa)
    grupo_norm = normalize_text(categoria_grupo)
    sub_norm = normalize_text(subcategoria)

    candidatos = catalogo
    if ra_norm or grupo_norm or sub_norm:
        filtrados = []
        for doc in catalogo:
            meta = doc.get("metadata", {})
            if ra_norm and ra_norm not in normalize_text(meta.get("regiao_administrativa", "")):
                continue
            if grupo_norm and normalize_text(meta.get("categoria_grupo", "")) != grupo_norm:
                continue
            if sub_norm and normalize_text(meta.get("subcategoria", "")) != sub_norm:
                continue
            filtrados.append(doc)
        if not filtrados:
            return None
        candidatos = filtrados

    # 1. Correspondência exata de código ou nome
    for doc in candidatos:
        meta = doc.get("metadata", {})
        codigo = normalize_text(meta.get("codigo", ""))
        nome = normalize_text(meta.get("nome", ""))
        if termo_norm in (codigo, nome):
            return doc

    # Se o termo for apenas o nome de uma Região Administrativa (ex.: "Sobradinho"),
    # sem filtro de subcategoria/grupo, não faz match parcial com um estabelecimento qualquer da RA.
    if not (sub_norm or grupo_norm) and normalize_text(normalize_ra_name(termo)) == termo_norm and termo_norm in _RAS_DF:
        return None

    # Se o termo pede uma categoria ("padaria em ..."), as etapas aproximadas só aceitam
    # locais compatíveis com ela (#146).
    pedidas = _categorias_pedidas(termo_norm)

    # 2. Correspondência direta de substring no título ou nome (prioriza quem tem horário cadastrado)
    matches_substr = [
        doc for doc in candidatos
        if (termo_norm in normalize_text(doc.get("metadata", {}).get("nome", ""))
            or termo_norm in normalize_text(doc.get("title", "")))
        and _categoria_compativel(doc, pedidas)
    ]
    if matches_substr:
        return max(
            matches_substr,
            key=lambda d: (
                bool(str(d.get("metadata", {}).get("horarios") or "").strip()),
                bool(str(d.get("metadata", {}).get("coletado_em") or "").strip()),
            ),
        )

    # 3. Correspondência se o nome do local estiver contido na busca (ex: "passeio na Torre de TV")
    for doc in candidatos:
        meta = doc.get("metadata", {})
        if _eh_osm(meta):
            continue
        nome = normalize_text(meta.get("nome", ""))
        if len(nome) >= 4 and _contem_palavras(termo_norm, nome) and _categoria_compativel(doc, pedidas):
            return doc

    # 4. Correspondência por sobreposição de termos-chave (apenas catálogo curado; evita falso positivo em termos genéricos)
    #    Palavras de localização não contam: "Samambaia Norte" sozinho não prova que é o mesmo
    #    lugar (#146). Só o catálogo curado entra: escolher um entre milhares de estabelecimentos
    #    do OSM por palavras em comum devolve locais errados; nesses casos o usuário recebe a
    #    busca do Google Maps.
    stopwords = {"de", "da", "do", "das", "dos", "em", "no", "na", "nos", "nas", "o", "a", "os", "as", "e", "para", "com"}
    palavras_busca = {
        p for p in termo_norm.split()
        if p not in stopwords and p not in _PALAVRAS_LOCALIZACAO and len(p) >= 2
    }
    if palavras_busca:
        melhor_doc = None
        melhor_score = 0
        for doc in candidatos:
            meta = doc.get("metadata", {})
            if _eh_osm(meta) or not _categoria_compativel(doc, pedidas):
                continue
            nome = normalize_text(meta.get("nome", ""))
            titulo = normalize_text(doc.get("title", ""))
            doc_words = set(nome.split()) | set(titulo.split())
            inter = palavras_busca.intersection(doc_words)
            if len(inter) > melhor_score:
                melhor_score = len(inter)
                melhor_doc = doc
        if melhor_doc and melhor_score >= 2:
            return melhor_doc

    # 5. Busca genérica por subcategoria/grupo apenas quando o termo não especifica outro nome
    if sub_norm or grupo_norm:
        termos_filtro = {
            t for t in (sub_norm, sub_norm.replace("_", " "), grupo_norm, grupo_norm.replace("_", " ")) if t
        }
        if termo_norm in termos_filtro:
            return candidatos[0] if candidatos else None
    for doc in candidatos:
        meta = doc.get("metadata", {})
        sub = normalize_text(meta.get("subcategoria", ""))
        grp = normalize_text(meta.get("categoria_grupo", ""))
        if (sub and sub.replace("_", " ") == termo_norm) or (grp and grp.replace("_", " ") == termo_norm):
            return doc

    return None


def formatar_resposta_chat(
    termo: str,
    no_catalogo: bool,
    status: str,
    aberto_agora: bool | None,
    mensagem: str,
    nome_local: str | None,
    regiao: str | None,
    endereco: str | None,
    maps_links: dict[str, str],
    coletado_em: str | None = None,
    data_ref: datetime | None = None,
) -> str:
    """Monta a resposta em Markdown formatada com emojis e links para o chat."""
    linhas = []

    if no_catalogo and nome_local:
        if status == "aberto":
            icone = "🟢"
            status_txt = "Aberto agora!"
        elif status == "fechado":
            icone = "🔴"
            status_txt = "Fechado no momento"
        elif status == "agendamento":
            icone = "📅"
            status_txt = "Sob agendamento / reserva"
        else:
            icone = "ℹ️"
            status_txt = "Horário sob consulta"

        linhas.append(f"{icone} **{nome_local} — {status_txt}**")
        linhas.append(f"* **Situação:** {mensagem}")
        if regiao:
            linhas.append(f"* **Região Administrativa:** {regiao}")
        if endereco:
            linhas.append(f"* **Endereço:** {endereco}")
        if coletado_em:
            try:
                dt_coleta = datetime.fromisoformat(str(coletado_em).replace("Z", "+00:00"))
                if dt_coleta.tzinfo is None:
                    dt_coleta = dt_coleta.replace(tzinfo=TZ_BRASILIA)
                ref = data_ref or datetime.now(TZ_BRASILIA)
                if ref.tzinfo is None:
                    ref = ref.replace(tzinfo=TZ_BRASILIA)
                if (ref - dt_coleta).days > DIAS_AVISO_COLETA_ANTIGA:
                    linhas.append(
                        f"* ⚠️ *Dados coletados em {dt_coleta.strftime('%d/%m/%Y')} — confirme o horário no link do Google Maps antes de sair.*"
                    )
            except ValueError:
                pass

        linhas.append("\n🗺️ **Ações Rápidas no Google Maps:**")
        linhas.append(f"* 📍 [Ver local no Google Maps]({maps_links['maps_local']})")
        linhas.append(f"* 🛍️ [Ver lojas e comércio abertos no entorno]({maps_links['maps_lojas_entorno']})")
        linhas.append(f"* 🚗 [Traçar rota / Como chegar]({maps_links['maps_como_chegar']})")
    else:
        linhas.append(f"🔍 **Busca de Lojas e Comércio: '{termo}'**")
        linhas.append("* Esse estabelecimento ou região específica não consta no catálogo interno do BSBora, mas preparamos a busca oficial para você consultar o que está aberto agora no Google Maps:")
        linhas.append("\n🗺️ **Explorar no Google Maps:**")
        linhas.append(f"* 🛍️ [Ver lojas e comércios abertos agora]({maps_links['maps_lojas_entorno']})")
        linhas.append(f"* 📍 [Ver mapa da região]({maps_links['maps_local']})")

    return "\n".join(linhas)


def consultar_lojas_comercio(
    termo: str,
    regiao_administrativa: str | None = None,
    data_hora: datetime | None = None,
    catalogo: list[dict[str, Any]] | None = None,
    categoria_grupo: str | None = None,
    subcategoria: str | None = None,
) -> StoreCheckResponse:
    """
    Ponto de entrada principal:
    - Se estiver no catálogo: avalia horários deterministicamente + gera links Google Maps.
    - Se não estiver no catálogo: preserva grounding e constrói link inteligente para busca em tempo real.
    """
    termo_limpo = termo.strip()
    doc = buscar_local_catalogo(
        termo_limpo,
        catalogo=catalogo,
        regiao_administrativa=regiao_administrativa,
        categoria_grupo=categoria_grupo,
        subcategoria=subcategoria,
    )

    if doc:
        meta = doc.get("metadata", {})
        nome_local = meta.get("nome") or doc.get("title") or termo_limpo
        codigo_local = meta.get("codigo")
        ra = meta.get("regiao_administrativa") or regiao_administrativa or "Brasília"
        endereco = meta.get("endereco")
        coletado_em = meta.get("coletado_em") or None
        horarios = meta.get("horarios")

        avaliacao = verificar_funcionamento(horarios, data_hora=data_hora)
        maps_links = gerar_links_google_maps(nome_local, regiao_administrativa=ra)

        chat_resp = formatar_resposta_chat(
            termo=termo_limpo,
            no_catalogo=True,
            status=avaliacao["status"],
            aberto_agora=avaliacao["aberto_agora"],
            mensagem=avaliacao["mensagem"],
            nome_local=nome_local,
            regiao=ra,
            endereco=endereco,
            maps_links=maps_links,
            coletado_em=coletado_em,
            data_ref=data_hora,
        )

        return StoreCheckResponse(
            termo_buscado=termo_limpo,
            no_catalogo=True,
            status=avaliacao["status"],
            aberto_agora=avaliacao["aberto_agora"],
            mensagem=avaliacao["mensagem"],
            nome_local=nome_local,
            codigo_local=codigo_local,
            regiao_administrativa=ra,
            endereco=endereco,
            horario_cadastrado=horarios,
            coletado_em=coletado_em,
            maps_local=maps_links["maps_local"],
            maps_lojas_entorno=maps_links["maps_lojas_entorno"],
            maps_como_chegar=maps_links["maps_como_chegar"],
            resposta_formatada_chat=chat_resp,
        )

    # Cenário B: Não encontrado no catálogo interno
    # Verifica se o termo cita uma RA conhecida
    ra_resolvida = regiao_administrativa
    if not ra_resolvida:
        ra_tentativa = normalize_ra_name(termo_limpo)
        if ra_tentativa != termo_limpo:
            ra_resolvida = ra_tentativa

    maps_links = gerar_links_google_maps(termo_limpo, regiao_administrativa=ra_resolvida)
    msg_fora_catalogo = (
        f"Estabelecimento ou termo '{termo_limpo}' não cadastrado no catálogo do BSBora. "
        "Acesso fornecido via busca em tempo real do Google Maps."
    )

    chat_resp = formatar_resposta_chat(
        termo=termo_limpo,
        no_catalogo=False,
        status="desconhecido",
        aberto_agora=None,
        mensagem=msg_fora_catalogo,
        nome_local=None,
        regiao=ra_resolvida,
        endereco=None,
        maps_links=maps_links,
    )

    return StoreCheckResponse(
        termo_buscado=termo_limpo,
        no_catalogo=False,
        status="desconhecido",
        aberto_agora=None,
        mensagem=msg_fora_catalogo,
        nome_local=None,
        codigo_local=None,
        regiao_administrativa=ra_resolvida,
        endereco=None,
        horario_cadastrado=None,
        maps_local=maps_links["maps_local"],
        maps_lojas_entorno=maps_links["maps_lojas_entorno"],
        maps_como_chegar=maps_links["maps_como_chegar"],
        resposta_formatada_chat=chat_resp,
    )


class StoresTool:
    """Ferramenta de Lojas e Comércio para chamada pelos Agentes (Eventos ou Orquestrador)."""

    def check(
        self,
        termo: str,
        regiao_administrativa: str | None = None,
        data_hora: datetime | None = None,
    ) -> StoreCheckResponse:
        return consultar_lojas_comercio(
            termo=termo,
            regiao_administrativa=regiao_administrativa,
            data_hora=data_hora,
        )


def _distancia_haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    import math
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def buscar_entorno_por_coordenada(
    lat: float,
    lon: float,
    *,
    subcategorias: tuple[str, ...] | list[str] | None = None,
    categoria_grupo: str | None = None,
    data_hora: datetime | None = None,
    raio_km: float = 2.0,
    limite: int = 5,
    catalogo: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Retorna estabelecimentos próximos a `(lat, lon)` ordenados por distância."""
    docs = catalogo if catalogo is not None else carregar_catalogo_passeios()
    subs_norm = {normalize_text(s) for s in (subcategorias or []) if s}
    grupo_norm = normalize_text(categoria_grupo)
    resultados: list[dict[str, Any]] = []

    for doc in docs:
        meta = doc.get("metadata", {})
        d_lat, d_lon = meta.get("latitude"), meta.get("longitude")
        if d_lat is None or d_lon is None:
            continue
        if grupo_norm and normalize_text(meta.get("categoria_grupo", "")) != grupo_norm:
            continue
        if subs_norm and normalize_text(meta.get("subcategoria", "")) not in subs_norm:
            continue
        dist = _distancia_haversine_km(float(lat), float(lon), float(d_lat), float(d_lon))
        if dist > raio_km:
            continue
        horarios = meta.get("horarios")
        func = verificar_funcionamento(horarios, data_hora=data_hora) if horarios else {"status": "desconhecido", "aberto_agora": None}
        if data_hora is not None and func.get("aberto_agora") is False:
            continue
        resultados.append({
            "codigo": meta.get("codigo"),
            "nome": meta.get("nome") or doc.get("title"),
            "subcategoria": meta.get("subcategoria"),
            "categoria_grupo": meta.get("categoria_grupo"),
            "regiao_administrativa": meta.get("regiao_administrativa"),
            "endereco": meta.get("endereco"),
            "distancia_km": round(dist, 2),
            "status": func.get("status"),
            "aberto_agora": func.get("aberto_agora"),
        })

    resultados.sort(key=lambda item: (item["distancia_km"], str(item["nome"] or "")))
    return resultados[:limite]



