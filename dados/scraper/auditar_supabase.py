"""Auditor e reconciliador da tabela `eventos_brasilia` (ou `eventos_sympla`) no Supabase.

Permite inspecionar todos os registros com `publicado=true` no Supabase, identificar
inconsistências (vencidos, inclusive com `data_fim` nula; fora do DF; sem datas; ou
obsoletos há mais de N dias sem coleta) e despublicá-los (`publicado=false`) com
segurança via PATCH (sem DELETE).

Como executar:
  # Apenas auditar (somente leitura)
  python -m dados.scraper.auditar_supabase

  # Auditar comparando contra o catálogo consolidado local
  python -m dados.scraper.auditar_supabase --comparar-local

  # Despublicar um ID específico (ex.: SMP-3625155)
  python -m dados.scraper.auditar_supabase --id SMP-3625155 --aplicar

  # Despublicar todos os registros problemáticos encontrados na auditoria
  python -m dados.scraper.auditar_supabase --aplicar
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dados.scraper._common import (  # noqa: E402
    DF_LAT_MAX as LAT_MAX_DF,
    DF_LAT_MIN as LAT_MIN_DF,
    DF_LON_MAX as LON_MAX_DF,
    DF_LON_MIN as LON_MIN_DF,
    TZ_BRASILIA,
    _obter_credenciais_supabase,
    carregar_env,
    configurar_stdio_utf8,
    httpx,
)

carregar_env()
configurar_stdio_utf8()


def _parse_data_iso(valor: Any) -> str | None:
    if not valor:
        return None
    texto = str(valor).strip()
    return texto[:10] if len(texto) >= 10 else None


def _esta_fora_do_df(ev: dict[str, Any]) -> bool:
    """Valida coordenadas segundo a regra #78: ausência dupla explícita (None, None) é permitida."""
    lat = ev.get("latitude")
    lon = ev.get("longitude")
    if lat is None and lon is None:
        return False
    if lat is None or lon is None:
        return True
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (TypeError, ValueError):
        return True
    if not (-90.0 <= lat_f <= 90.0 and -180.0 <= lon_f <= 180.0):
        return True
    return not (LAT_MIN_DF <= lat_f <= LAT_MAX_DF and LON_MIN_DF <= lon_f <= LON_MAX_DF)


def classificar_registros_publicados(
    registros: list[dict[str, Any]],
    *,
    hoje_iso: str | None = None,
    dias_obsolescencia: int = 1,
    ids_locais: set[str] | None = None,
    ref_datetime: datetime | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Classifica registros publicados em categorias de auditoria."""
    agora = ref_datetime or datetime.now(TZ_BRASILIA)
    hoje = hoje_iso or agora.date().isoformat()
    limite_coleta = (agora - timedelta(days=max(1, dias_obsolescencia))).isoformat(timespec="seconds")

    resultado: dict[str, list[dict[str, Any]]] = {
        "vencidos": [],
        "sem_data": [],
        "fora_do_df": [],
        "sem_coordenadas": [],
        "obsoletos": [],
        "ausentes_no_consolidado": [],
    }

    for ev in registros:
        data_inicio = _parse_data_iso(ev.get("data_inicio"))
        data_fim = _parse_data_iso(ev.get("data_fim"))

        if data_fim and data_fim < hoje:
            resultado["vencidos"].append(ev)
        elif data_fim is None and data_inicio and data_inicio < hoje:
            resultado["vencidos"].append(ev)
        elif data_inicio is None and data_fim is None:
            resultado["sem_data"].append(ev)

        if ev.get("latitude") is None and ev.get("longitude") is None:
            resultado["sem_coordenadas"].append(ev)
        elif _esta_fora_do_df(ev):
            resultado["fora_do_df"].append(ev)

        coletado_em = str(ev.get("coletado_em") or "").strip()
        if not coletado_em or coletado_em[:19] < limite_coleta[:19]:
            resultado["obsoletos"].append(ev)

        if ids_locais is not None:
            id_ev = str(ev.get("id_evento") or "").strip()
            if id_ev and id_ev not in ids_locais:
                resultado["ausentes_no_consolidado"].append(ev)

    return resultado


def buscar_publicados_supabase(
    nome_tabela: str = "eventos_brasilia",
    tamanho_pagina: int = 1000,
    client: Any = None,
) -> list[dict[str, Any]]:
    """Busca todos os registros com `publicado=true` paginando via Range."""
    supabase_url, supabase_key = _obter_credenciais_supabase()
    if not supabase_url or not supabase_key or httpx is None:
        raise RuntimeError("Credenciais SUPABASE_URL / SUPABASE_SERVICE_KEY não configuradas.")

    colunas = "id_evento,fonte,nome_evento,regiao_administrativa,latitude,longitude,data_inicio,data_fim,coletado_em,publicado"
    base_url = f"{supabase_url.rstrip('/')}/rest/v1/{nome_tabela}?select={colunas}&publicado=eq.true&order=coletado_em.asc"

    registros: list[dict[str, Any]] = []
    offset = 0

    def _exec(c: Any) -> None:
        nonlocal offset
        while True:
            headers = {
                "apikey": supabase_key,
                "Authorization": f"Bearer {supabase_key}",
                "Range": f"{offset}-{offset + tamanho_pagina - 1}",
            }
            resp = c.get(base_url, headers=headers)
            if resp.status_code not in (200, 206):
                raise RuntimeError(f"Falha ao consultar {nome_tabela}: HTTP {resp.status_code} - {resp.text[:200]}")
            pagina = resp.json()
            if not isinstance(pagina, list) or not pagina:
                break
            registros.extend(pagina)
            if len(pagina) < tamanho_pagina:
                break
            offset += tamanho_pagina

    if client is not None:
        _exec(client)
    else:
        with httpx.Client(timeout=20.0) as c:
            _exec(c)

    return registros


def despublicar_por_ids_supabase(
    ids_evento: list[str],
    nome_tabela: str = "eventos_brasilia",
    lote_tamanho: int = 50,
    client: Any = None,
) -> int:
    """Marca `publicado=false` para a lista de `id_evento` informada via PATCH."""
    if not ids_evento:
        return 0
    supabase_url, supabase_key = _obter_credenciais_supabase()
    if not supabase_url or not supabase_key or httpx is None:
        raise RuntimeError("Credenciais SUPABASE_URL / SUPABASE_SERVICE_KEY não configuradas.")

    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }

    total = 0

    def _exec(c: Any) -> None:
        nonlocal total
        for i in range(0, len(ids_evento), lote_tamanho):
            lote = ids_evento[i : i + lote_tamanho]
            filtro_in = ",".join(lote)
            endpoint = f"{supabase_url.rstrip('/')}/rest/v1/{nome_tabela}?id_evento=in.({filtro_in})&publicado=eq.true"
            resp = c.patch(endpoint, headers=headers, json={"publicado": False})
            if resp.status_code in (200, 204):
                if resp.status_code == 200:
                    data = resp.json()
                    if isinstance(data, list):
                        total += len(data)
            else:
                raise RuntimeError(f"Erro PATCH Supabase: HTTP {resp.status_code} - {resp.text[:200]}")

    if client is not None:
        _exec(client)
    else:
        with httpx.Client(timeout=20.0) as c:
            _exec(c)

    return total


def _carregar_ids_consolidado_local() -> set[str]:
    caminho = ROOT / "dados" / "scraper" / "eventos_consolidados_brasilia.json"
    if not caminho.is_file():
        return set()
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    return {str(ev.get("id_evento", "")).strip() for ev in dados if ev.get("id_evento")}


def main() -> int:
    parser = argparse.ArgumentParser(description="Auditor e reconciliador de eventos publicados no Supabase.")
    parser.add_argument("--tabela", default="eventos_brasilia", help="Tabela alvo no Supabase (padrão: eventos_brasilia).")
    parser.add_argument("--dias-obsolescencia", type=int, default=1, help="Dias sem coleta para considerar obsoleto (padrão: 1).")
    parser.add_argument("--comparar-local", action="store_true", help="Compara contra dados/scraper/eventos_consolidados_brasilia.json.")
    parser.add_argument("--id", dest="ids_especificos", action="append", default=[], help="ID específico para despublicar.")
    parser.add_argument("--aplicar", action="store_true", help="Aplica PATCH publicado=false nos registros encontrados.")
    args = parser.parse_args()

    if args.ids_especificos:
        if not args.aplicar:
            print(f"[DRY-RUN] IDs informados para despublicação: {args.ids_especificos}. Passe --aplicar para executar.")
            return 0
        qtd = despublicar_por_ids_supabase(args.ids_especificos, nome_tabela=args.tabela)
        print(f"[OK] {qtd} registro(s) marcado(s) como publicado=false em '{args.tabela}'.")
        return 0

    registros = buscar_publicados_supabase(nome_tabela=args.tabela)
    ids_locais = _carregar_ids_consolidado_local() if args.comparar_local else None
    diagnostico = classificar_registros_publicados(
        registros,
        dias_obsolescencia=args.dias_obsolescencia,
        ids_locais=ids_locais,
    )

    print(f"Total de registros com publicado=true em '{args.tabela}': {len(registros)}")
    ids_alvo: list[str] = []
    vistos: set[str] = set()
    for cat, itens in diagnostico.items():
        print(f"  - {cat}: {len(itens)}")
        for item in itens[:10]:
            print(f"      * {item.get('id_evento')} | {item.get('fonte')} | {item.get('nome_evento')} | coleta={item.get('coletado_em')}")
        if cat == "sem_coordenadas":
            continue
        for item in itens:
            id_ev = str(item.get("id_evento") or "").strip()
            if id_ev and id_ev not in vistos:
                vistos.add(id_ev)
                ids_alvo.append(id_ev)

    if not ids_alvo:
        print("Nenhuma inconsistência encontrada.")
        return 0

    if not args.aplicar:
        print(f"\n[DRY-RUN] {len(ids_alvo)} registro(s) único(s) elegíveis para publicado=false. Execute com --aplicar para corrigir.")
        return 0

    qtd = despublicar_por_ids_supabase(ids_alvo, nome_tabela=args.tabela)
    print(f"\n[OK] {qtd} registro(s) marcado(s) como publicado=false em '{args.tabela}'.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

