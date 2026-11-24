"""Orquestrador e Coletor Unificado de Eventos em Brasília (BSBora).

Módulo sênior de engenharia de dados do projeto BSBora (Challenge 2).
Compatível com Windows, macOS e Linux.

O que faz:
  1. Orquestra a execução integrada dos coletores culturais e de entretenimento da capital:
     - Sympla Brasília (shows, teatro, gastronomia, festivais);
     - Grade Geek e Torneios de Games (Start.gg, luderias BGC/Asgard/Gruta, Anime Summit);
     - CCBB Brasília (exposições, cinema de arte, espetáculos teatrais, música instrumental).
  2. Garante conformidade estrita com o contrato canônico COLUNAS_EVENTOS (23 colunas).
  3. Gera arquivos locais atômicos individuais (por fonte) e unificados:
     - `eventos_consolidados_brasilia.csv` (utf-8-sig para Excel/Sheets);
     - `eventos_consolidados_brasilia.json` (para consumo de IA / RAG / agentes);
     - `eventos_consolidados_metricas.json` (telemetria e observabilidade executiva).
  4. Sincroniza em lotes idempotentes com o Supabase (tabela `eventos_sympla`),
     respeitando chaves e integridade relacional.

Como executar:
  python -m dados.scraper.coletar_todos_eventos
  python -m dados.scraper.coletar_todos_eventos --sem-supabase --salvar-metricas --verbose
  python -m dados.scraper.coletar_todos_eventos --somente-geek --somente-ccbb
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import os
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

# Garante que a raiz do projeto esteja no sys.path
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dados.scraper.ccbb_eventos import (
    coletar_eventos_ccbb_com_metricas,
    salvar_csv_ccbb,
    salvar_json_ccbb,
    salvar_metricas_ccbb,
    sincronizar_supabase_ccbb,
)
from dados.scraper.espacos_culturais_eventos import (
    coletar_eventos_culturais_com_metricas,
    salvar_csv_culturais,
    salvar_json_culturais,
    salvar_metricas_culturais,
)
from dados.scraper.luma_meetup_eventos import (
    coletar_eventos_tech_rpg_com_metricas,
    salvar_csv_tech_rpg,
    salvar_json_tech_rpg,
    salvar_metricas_tech_rpg,
)
from dados.scraper.esportes_corridas_eventos import (
    coletar_eventos_esportes_com_metricas,
    salvar_csv_esportes,
    salvar_json_esportes,
    salvar_metricas_esportes,
)
from dados.scraper.gastronomia_feiras_eventos import (
    coletar_eventos_gastronomia_com_metricas,
    salvar_csv_gastronomia,
    salvar_json_gastronomia,
    salvar_metricas_gastronomia,
)
from dados.scraper.bilheteria_digital_eventos import (
    coletar_eventos_bilheteria_com_metricas,
    salvar_csv_bilheteria,
    salvar_json_bilheteria,
    salvar_metricas_bilheteria,
)
from dados.scraper.turismo_civico_eventos import (
    coletar_eventos_turismo_civico_com_metricas,
    salvar_csv_turismo_civico,
    salvar_json_turismo_civico,
    salvar_metricas_turismo_civico,
)
from dados.scraper.infantil_familia_eventos import (
    coletar_eventos_infantil_com_metricas,
    salvar_csv_infantil,
    salvar_json_infantil,
    salvar_metricas_infantil,
)
from dados.scraper.ecoturismo_natureza_eventos import (
    coletar_eventos_ecoturismo_com_metricas,
    salvar_csv_ecoturismo,
    salvar_json_ecoturismo,
    salvar_metricas_ecoturismo,
)
from dados.scraper.geek_eventos import (
    coletar_eventos_geek_com_metricas,
    salvar_csv_geek,
    salvar_json_geek,
    salvar_metricas_geek,
    sincronizar_supabase_geek,
)
from dados.scraper.sympla_eventos import (
    COLUNAS_EVENTOS,
    _escrever_atomico,
    coletar_eventos_sympla_com_metricas,
    salvar_csv as salvar_csv_sympla,
    salvar_json as salvar_json_sympla,
    salvar_metricas as salvar_metricas_sympla,
    sincronizar_supabase as sincronizar_supabase_sympla,
)

logger = logging.getLogger("bsbora.scraper.orquestrador")
TZ_BRASILIA = ZoneInfo("America/Sao_Paulo")


@dataclass
class MetricasConsolidadas:
    """Relatório executivo agregado de toda a malha de eventos de Brasília."""

    executado_em: str = ""
    duracao_total_segundos: float = 0.0
    total_eventos_consolidados: int = 0
    total_duplicatas_removidas: int = 0
    fontes_executadas: list[str] = field(default_factory=list)
    detalhes_por_fonte: dict[str, dict[str, Any]] = field(default_factory=dict)
    distribuicao_ra: dict[str, int] = field(default_factory=dict)
    distribuicao_categoria: dict[str, int] = field(default_factory=dict)
    total_sincronizado_supabase: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def consolidar_eventos(
    paginas_sympla: int = 2,
    incluir_sympla: bool = True,
    incluir_geek: bool = True,
    incluir_ccbb: bool = True,
    incluir_culturais: bool = True,
    incluir_tech_rpg: bool = True,
    incluir_esportes: bool = True,
    incluir_gastronomia: bool = True,
    incluir_bilheteria_digital: bool = True,
    incluir_turismo_civico: bool = True,
    incluir_infantil_familia: bool = True,
    incluir_ecoturismo: bool = True,
    permitir_fallback: bool = True,
) -> tuple[list[dict[str, Any]], MetricasConsolidadas]:
    """Executa a coleta de todas as fontes habilitadas e gera dataset consolidado."""
    inicio_perf = time.perf_counter()
    agora = datetime.now(TZ_BRASILIA).isoformat(timespec="seconds")
    metricas = MetricasConsolidadas(executado_em=agora)

    todos_eventos: list[dict[str, Any]] = []
    ids_vistos: set[str] = set()

    # 1. Coletor Sympla
    if incluir_sympla:
        try:
            evs_sympla, met_sympla = coletar_eventos_sympla_com_metricas(
                paginas=paginas_sympla,
                permitir_fallback=permitir_fallback,
            )
            # Se ativou fallback offline mas já existe um snapshot rico gravado em disco, preserva o catálogo
            arquivo_disco = Path(__file__).resolve().parent / "eventos_brasilia.json"
            if met_sympla.usou_fallback and arquivo_disco.is_file():
                try:
                    evs_disco = json.loads(arquivo_disco.read_text(encoding="utf-8"))
                    if isinstance(evs_disco, list) and len(evs_disco) > len(evs_sympla):
                        evs_sympla = evs_disco
                except Exception:
                    pass

            metricas.fontes_executadas.append("sympla")
            metricas.detalhes_por_fonte["sympla"] = met_sympla.to_dict()
            for ev in evs_sympla:
                if ev["id_evento"] not in ids_vistos:
                    ids_vistos.add(ev["id_evento"])
                    todos_eventos.append(ev)
                else:
                    metricas.total_duplicatas_removidas += 1
        except Exception as exc:
            logger.error("Falha ao coletar Sympla: %s", exc)
            metricas.detalhes_por_fonte["sympla"] = {"erro": str(exc)}

    # 2. Coletor Geek & Torneios
    if incluir_geek:
        try:
            evs_geek, met_geek = coletar_eventos_geek_com_metricas(
                permitir_fallback=permitir_fallback,
            )
            metricas.fontes_executadas.append("geek_torneios")
            metricas.detalhes_por_fonte["geek_torneios"] = met_geek.to_dict()
            for ev in evs_geek:
                if ev["id_evento"] not in ids_vistos:
                    ids_vistos.add(ev["id_evento"])
                    todos_eventos.append(ev)
                else:
                    metricas.total_duplicatas_removidas += 1
        except Exception as exc:
            logger.error("Falha ao coletar Geek: %s", exc)
            metricas.detalhes_por_fonte["geek_torneios"] = {"erro": str(exc)}

    # 3. Coletor CCBB Brasília
    if incluir_ccbb:
        try:
            evs_ccbb, met_ccbb = coletar_eventos_ccbb_com_metricas(
                permitir_fallback=permitir_fallback,
            )
            metricas.fontes_executadas.append("ccbb_brasilia")
            metricas.detalhes_por_fonte["ccbb_brasilia"] = met_ccbb.to_dict()
            for ev in evs_ccbb:
                if ev["id_evento"] not in ids_vistos:
                    ids_vistos.add(ev["id_evento"])
                    todos_eventos.append(ev)
                else:
                    metricas.total_duplicatas_removidas += 1
        except Exception as exc:
            logger.error("Falha ao coletar CCBB: %s", exc)
            metricas.detalhes_por_fonte["ccbb_brasilia"] = {"erro": str(exc)}

    # 4. Coletor Espaços Culturais Públicos & Cena Independente (Caixa, Renato Russo, Cine Brasília, Shotgun)
    if incluir_culturais:
        try:
            evs_cult, met_cult = coletar_eventos_culturais_com_metricas(
                permitir_fallback=permitir_fallback,
            )
            metricas.fontes_executadas.append("espacos_culturais")
            metricas.detalhes_por_fonte["espacos_culturais"] = met_cult.to_dict()
            for ev in evs_cult:
                if ev["id_evento"] not in ids_vistos:
                    ids_vistos.add(ev["id_evento"])
                    todos_eventos.append(ev)
                else:
                    metricas.total_duplicatas_removidas += 1
        except Exception as exc:
            logger.error("Falha ao coletar Espaços Culturais: %s", exc)
            metricas.detalhes_por_fonte["espacos_culturais"] = {"erro": str(exc)}

    # 5. Coletor Comunidades Tech & RPG (Luma e Meetup Brasília)
    if incluir_tech_rpg:
        try:
            evs_tech, met_tech = coletar_eventos_tech_rpg_com_metricas(
                permitir_fallback=permitir_fallback,
            )
            metricas.fontes_executadas.append("tech_rpg_comunidades")
            metricas.detalhes_por_fonte["tech_rpg_comunidades"] = met_tech.to_dict()
            for ev in evs_tech:
                if ev["id_evento"] not in ids_vistos:
                    ids_vistos.add(ev["id_evento"])
                    todos_eventos.append(ev)
                else:
                    metricas.total_duplicatas_removidas += 1
        except Exception as exc:
            logger.error("Falha ao coletar Comunidades Tech/RPG: %s", exc)
            metricas.detalhes_por_fonte["tech_rpg_comunidades"] = {"erro": str(exc)}

    # 6. Coletor Corridas de Rua e Esportes ao Ar Livre (Ticket Sports, Central da Corrida, Eixão, Parques)
    if incluir_esportes:
        try:
            evs_esp, met_esp = coletar_eventos_esportes_com_metricas(
                permitir_fallback=permitir_fallback,
            )
            metricas.fontes_executadas.append("esportes_corridas")
            metricas.detalhes_por_fonte["esportes_corridas"] = met_esp.to_dict()
            for ev in evs_esp:
                if ev["id_evento"] not in ids_vistos:
                    ids_vistos.add(ev["id_evento"])
                    todos_eventos.append(ev)
                else:
                    metricas.total_duplicatas_removidas += 1
        except Exception as exc:
            logger.error("Falha ao coletar Esportes/Corridas: %s", exc)
            metricas.detalhes_por_fonte["esportes_corridas"] = {"erro": str(exc)}

    # 7. Coletor Gastronomia Tradicional & Feiras de Rua (Torre de TV, Quituart, Feira do Guará, Ceilândia, Taguatinga)
    if incluir_gastronomia:
        try:
            evs_gast, met_gast = coletar_eventos_gastronomia_com_metricas(
                permitir_fallback=permitir_fallback,
            )
            metricas.fontes_executadas.append("gastronomia_feiras")
            metricas.detalhes_por_fonte["gastronomia_feiras"] = met_gast.to_dict()
            for ev in evs_gast:
                if ev["id_evento"] not in ids_vistos:
                    ids_vistos.add(ev["id_evento"])
                    todos_eventos.append(ev)
                else:
                    metricas.total_duplicatas_removidas += 1
        except Exception as exc:
            logger.error("Falha ao coletar Gastronomia/Feiras: %s", exc)
            metricas.detalhes_por_fonte["gastronomia_feiras"] = {"erro": str(exc)}

    # 8. Coletor Bilheteria Digital (Shows, Teatros, Stand-up, Grandes Espetáculos em Brasília)
    if incluir_bilheteria_digital:
        try:
            evs_bilh, met_bilh = coletar_eventos_bilheteria_com_metricas(
                permitir_fallback=permitir_fallback,
            )
            metricas.fontes_executadas.append("bilheteria_digital")
            metricas.detalhes_por_fonte["bilheteria_digital"] = met_bilh.to_dict()
            for ev in evs_bilh:
                if ev["id_evento"] not in ids_vistos:
                    ids_vistos.add(ev["id_evento"])
                    todos_eventos.append(ev)
                else:
                    metricas.total_duplicatas_removidas += 1
        except Exception as exc:
            logger.error("Falha ao coletar Bilheteria Digital: %s", exc)
            metricas.detalhes_por_fonte["bilheteria_digital"] = {"erro": str(exc)}

    # 9. Coletor Turismo Cívico & Solenidades Públicas Candangas (Troca da Bandeira, Palácios, Catetinho, Museus)
    if incluir_turismo_civico:
        try:
            evs_civ, met_civ = coletar_eventos_turismo_civico_com_metricas(
                permitir_fallback=permitir_fallback,
            )
            metricas.fontes_executadas.append("turismo_civico")
            metricas.detalhes_por_fonte["turismo_civico"] = met_civ.to_dict()
            for ev in evs_civ:
                if ev["id_evento"] not in ids_vistos:
                    ids_vistos.add(ev["id_evento"])
                    todos_eventos.append(ev)
                else:
                    metricas.total_duplicatas_removidas += 1
        except Exception as exc:
            logger.error("Falha ao coletar Turismo Cívico: %s", exc)
            metricas.detalhes_por_fonte["turismo_civico"] = {"erro": str(exc)}

    # 10. Coletor Família, Infantil e Atividades Educativas (Planetário, Zoológico, SESI Lab, Nicolândia, Fazendinhas)
    if incluir_infantil_familia:
        try:
            evs_inf, met_inf = coletar_eventos_infantil_com_metricas(
                permitir_fallback=permitir_fallback,
            )
            metricas.fontes_executadas.append("infantil_familia")
            metricas.detalhes_por_fonte["infantil_familia"] = met_inf.to_dict()
            for ev in evs_inf:
                if ev["id_evento"] not in ids_vistos:
                    ids_vistos.add(ev["id_evento"])
                    todos_eventos.append(ev)
                else:
                    metricas.total_duplicatas_removidas += 1
        except Exception as exc:
            logger.error("Falha ao coletar Infantil/Família: %s", exc)
            metricas.detalhes_por_fonte["infantil_familia"] = {"erro": str(exc)}

    # 11. Coletor Ecoturismo, Cachoeiras e Natureza Ativa (Poço Azul, Chapada Imperial, Tororó, FLONA, Olhos D'Água)
    if incluir_ecoturismo:
        try:
            evs_eco, met_eco = coletar_eventos_ecoturismo_com_metricas(
                permitir_fallback=permitir_fallback,
            )
            metricas.fontes_executadas.append("ecoturismo_natureza")
            metricas.detalhes_por_fonte["ecoturismo_natureza"] = met_eco.to_dict()
            for ev in evs_eco:
                if ev["id_evento"] not in ids_vistos:
                    ids_vistos.add(ev["id_evento"])
                    todos_eventos.append(ev)
                else:
                    metricas.total_duplicatas_removidas += 1
        except Exception as exc:
            logger.error("Falha ao coletar Ecoturismo/Natureza: %s", exc)
            metricas.detalhes_por_fonte["ecoturismo_natureza"] = {"erro": str(exc)}

    # Ordenação canônica por data, horário e título
    todos_eventos.sort(
        key=lambda r: (
            r.get("data_inicio") or "9999-12-31",
            r.get("hora_inicio") or "99:99",
            r.get("nome_evento") or "",
        )
    )

    from collections import Counter

    metricas.total_eventos_consolidados = len(todos_eventos)
    metricas.distribuicao_ra = dict(Counter(r["regiao_administrativa"] for r in todos_eventos).most_common())
    metricas.distribuicao_categoria = dict(Counter(r["categoria"] for r in todos_eventos).most_common())
    metricas.duracao_total_segundos = round(time.perf_counter() - inicio_perf, 3)

    return todos_eventos, metricas


def salvar_csv_consolidado(registros: list[dict[str, Any]], destino: Path | None = None) -> Path:
    """Salva o catálogo completo e unificado em CSV utf-8-sig."""
    if destino is None:
        destino = Path(__file__).resolve().parent / "eventos_consolidados_brasilia.csv"

    def _write(path: Path) -> None:
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=COLUNAS_EVENTOS, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(registros)

    return _escrever_atomico(destino, _write)


def salvar_json_consolidado(registros: list[dict[str, Any]], destino: Path | None = None) -> Path:
    """Salva o catálogo completo e unificado em JSON estruturado."""
    if destino is None:
        destino = Path(__file__).resolve().parent / "eventos_consolidados_brasilia.json"

    def _write(path: Path) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(registros, f, indent=2, ensure_ascii=False)

    return _escrever_atomico(destino, _write)


def salvar_metricas_consolidadas(metricas: MetricasConsolidadas, destino: Path | None = None) -> Path:
    """Salva a telemetria executiva em JSON."""
    if destino is None:
        destino = Path(__file__).resolve().parent / "eventos_consolidados_metricas.json"

    def _write(path: Path) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(metricas.to_dict(), f, indent=2, ensure_ascii=False)

    return _escrever_atomico(destino, _write)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Orquestrador unificado de coleta de eventos de Brasília — BSBora"
    )
    parser.add_argument("--paginas-sympla", type=int, default=2, help="Páginas a coletar da Sympla (padrão: 2)")
    parser.add_argument("--somente-sympla", action="store_true", help="Executa apenas o coletor da Sympla")
    parser.add_argument("--somente-geek", action="store_true", help="Executa apenas o coletor Geek/Torneios")
    parser.add_argument("--somente-ccbb", action="store_true", help="Executa apenas o coletor do CCBB Brasília")
    parser.add_argument("--somente-culturais", action="store_true", help="Executa apenas os Espaços Culturais Públicos e Independentes")
    parser.add_argument("--somente-tech-rpg", action="store_true", help="Executa apenas Comunidades Tech e RPG (Luma e Meetup)")
    parser.add_argument("--somente-esportes", action="store_true", help="Executa apenas Corridas de Rua e Esportes ao Ar Livre")
    parser.add_argument("--somente-gastronomia", action="store_true", help="Executa apenas Gastronomia Tradicional e Feiras de Rua")
    parser.add_argument("--somente-bilheteria", action="store_true", help="Executa apenas o coletor da Bilheteria Digital")
    parser.add_argument("--somente-turismo-civico", action="store_true", help="Executa apenas Turismo Cívico e Solenidades")
    parser.add_argument("--somente-infantil", action="store_true", help="Executa apenas Família, Infantil e Atividades Educativas")
    parser.add_argument("--somente-ecoturismo", action="store_true", help="Executa apenas Ecoturismo, Cachoeiras e Natureza Ativa")
    parser.add_argument("--sem-supabase", action="store_true", help="Desabilita sincronização com Supabase")
    parser.add_argument("--salvar-metricas", action="store_true", help="Salva relatório JSON consolidado")
    parser.add_argument("--saida-dir", type=Path, default=None, help="Diretório de destino para arquivos")
    parser.add_argument("--verbose", action="store_true", help="Habilita logs detalhados de depuração")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.WARNING,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    saida_dir = args.saida_dir or Path(__file__).resolve().parent

    # Configura seleção de fontes
    tem_filtro = (
        args.somente_sympla
        or args.somente_geek
        or args.somente_ccbb
        or args.somente_culturais
        or args.somente_tech_rpg
        or args.somente_esportes
        or args.somente_gastronomia
        or args.somente_bilheteria
        or args.somente_turismo_civico
        or args.somente_infantil
        or args.somente_ecoturismo
    )
    inc_sympla = args.somente_sympla if tem_filtro else True
    inc_geek = args.somente_geek if tem_filtro else True
    inc_ccbb = args.somente_ccbb if tem_filtro else True
    inc_culturais = args.somente_culturais if tem_filtro else True
    inc_tech_rpg = args.somente_tech_rpg if tem_filtro else True
    inc_esportes = args.somente_esportes if tem_filtro else True
    inc_gastronomia = args.somente_gastronomia if tem_filtro else True
    inc_bilheteria_digital = args.somente_bilheteria if tem_filtro else True
    inc_turismo_civico = args.somente_turismo_civico if tem_filtro else True
    inc_infantil_familia = args.somente_infantil if tem_filtro else True
    inc_ecoturismo = args.somente_ecoturismo if tem_filtro else True

    print("═══════════════════════════════════════════════════════════════════")
    print(" 🌟 BSBora — Orquestrador Unificado de Coleta Cultural e Lazer")
    print("═══════════════════════════════════════════════════════════════════")
    print(f" • Fontes ativas: "
          f"{'Sympla ' if inc_sympla else ''}"
          f"{'Geek/Torneios ' if inc_geek else ''}"
          f"{'CCBB ' if inc_ccbb else ''}"
          f"{'Espaços Culturais ' if inc_culturais else ''}"
          f"{'Comunidades Tech/RPG ' if inc_tech_rpg else ''}"
          f"{'Esportes/Corridas ' if inc_esportes else ''}"
          f"{'Gastronomia/Feiras ' if inc_gastronomia else ''}"
          f"{'Bilheteria Digital ' if inc_bilheteria_digital else ''}"
          f"{'Turismo Cívico ' if inc_turismo_civico else ''}"
          f"{'Infantil/Família ' if inc_infantil_familia else ''}"
          f"{'Ecoturismo/Natureza ' if inc_ecoturismo else ''}")

    eventos, metricas = consolidar_eventos(
        paginas_sympla=args.paginas_sympla,
        incluir_sympla=inc_sympla,
        incluir_geek=inc_geek,
        incluir_ccbb=inc_ccbb,
        incluir_culturais=inc_culturais,
        incluir_tech_rpg=inc_tech_rpg,
        incluir_esportes=inc_esportes,
        incluir_gastronomia=inc_gastronomia,
        incluir_bilheteria_digital=inc_bilheteria_digital,
        incluir_turismo_civico=inc_turismo_civico,
        incluir_infantil_familia=inc_infantil_familia,
        incluir_ecoturismo=inc_ecoturismo,
    )

    print(f" • Total de eventos consolidados: {metricas.total_eventos_consolidados}")
    print(f" • Duplicatas evitadas: {metricas.total_duplicatas_removidas}")
    print(f" • Tempo total de execução: {metricas.duracao_total_segundos:.2f}s")

    # Resumo das fontes
    for fonte, det in metricas.detalhes_por_fonte.items():
        val = det.get("eventos_validos", 0)
        fb = "Fallback RNF05" if det.get("usou_fallback") else "Live"
        print(f"   - {fonte.upper()}: {val} eventos ({fb})")

    if metricas.distribuicao_ra:
        top_ras = ", ".join(f"{ra} ({qtd})" for ra, qtd in list(metricas.distribuicao_ra.items())[:6])
        print(f" • Principais RAs: {top_ras}")

    # Salva arquivos individuais se não foi fallback sobre snapshot existente maior
    if inc_sympla and "sympla" in metricas.detalhes_por_fonte:
        evs_s = [e for e in eventos if e.get("fonte") == "sympla"]
        caminho_sympla_csv = saida_dir / "eventos_brasilia.csv"
        sobrescrever_sympla = True
        if metricas.detalhes_por_fonte["sympla"].get("usou_fallback") and caminho_sympla_csv.exists():
            sobrescrever_sympla = False
        if evs_s and sobrescrever_sympla:
            salvar_csv_sympla(evs_s, destino=caminho_sympla_csv)
            salvar_json_sympla(evs_s, destino=saida_dir / "eventos_brasilia.json")

    if inc_geek and "geek_torneios" in metricas.detalhes_por_fonte:
        evs_g = [e for e in eventos if e.get("id_evento", "").startswith("GEEK-")]
        if evs_g:
            salvar_csv_geek(evs_g, destino=saida_dir / "eventos_geek_brasilia.csv")
            salvar_json_geek(evs_g, destino=saida_dir / "eventos_geek_brasilia.json")

    if inc_ccbb and "ccbb_brasilia" in metricas.detalhes_por_fonte:
        evs_c = [e for e in eventos if e.get("fonte") == "ccbb_brasilia"]
        if evs_c:
            salvar_csv_ccbb(evs_c, destino=saida_dir / "eventos_ccbb_brasilia.csv")
            salvar_json_ccbb(evs_c, destino=saida_dir / "eventos_ccbb_brasilia.json")

    if inc_culturais and "espacos_culturais" in metricas.detalhes_por_fonte:
        evs_cult = [e for e in eventos if e.get("id_evento", "").startswith("CUL-")]
        if evs_cult:
            salvar_csv_culturais(evs_cult, caminho=saida_dir / "eventos_culturais_brasilia.csv")
            salvar_json_culturais(evs_cult, caminho=saida_dir / "eventos_culturais_brasilia.json")

    if inc_tech_rpg and "tech_rpg_comunidades" in metricas.detalhes_por_fonte:
        evs_tech = [e for e in eventos if e.get("id_evento", "").startswith("TEC-")]
        if evs_tech:
            salvar_csv_tech_rpg(evs_tech, caminho=saida_dir / "eventos_comunidades_brasilia.csv")
            salvar_json_tech_rpg(evs_tech, caminho=saida_dir / "eventos_comunidades_brasilia.json")

    if inc_esportes and "esportes_corridas" in metricas.detalhes_por_fonte:
        evs_esp = [e for e in eventos if e.get("fonte") in ("ticketsports", "central_corrida", "esportes_brasilia")]
        if evs_esp:
            salvar_csv_esportes(evs_esp, caminho=saida_dir / "eventos_esportes_brasilia.csv")
            salvar_json_esportes(evs_esp, caminho=saida_dir / "eventos_esportes_brasilia.json")

    if inc_gastronomia and "gastronomia_feiras" in metricas.detalhes_por_fonte:
        evs_gast = [e for e in eventos if e.get("fonte") == "gastronomia_feiras_brasilia"]
        if evs_gast:
            salvar_csv_gastronomia(evs_gast, caminho=saida_dir / "eventos_gastronomia_brasilia.csv")
            salvar_json_gastronomia(evs_gast, caminho=saida_dir / "eventos_gastronomia_brasilia.json")

    if inc_bilheteria_digital and "bilheteria_digital" in metricas.detalhes_por_fonte:
        evs_bilh = [e for e in eventos if e.get("fonte") == "bilheteria_digital"]
        if evs_bilh:
            salvar_csv_bilheteria(evs_bilh, caminho=saida_dir / "eventos_bilheteria_digital.csv")
            salvar_json_bilheteria(evs_bilh, caminho=saida_dir / "eventos_bilheteria_digital.json")

    if inc_turismo_civico and "turismo_civico" in metricas.detalhes_por_fonte:
        evs_civ = [e for e in eventos if e.get("fonte") == "turismo_civico"]
        if evs_civ:
            salvar_csv_turismo_civico(evs_civ, caminho=saida_dir / "eventos_turismo_civico.csv")
            salvar_json_turismo_civico(evs_civ, caminho=saida_dir / "eventos_turismo_civico.json")

    if inc_infantil_familia and "infantil_familia" in metricas.detalhes_por_fonte:
        evs_inf = [e for e in eventos if e.get("fonte") == "infantil_familia"]
        if evs_inf:
            salvar_csv_infantil(evs_inf, caminho=saida_dir / "eventos_infantil_brasilia.csv")
            salvar_json_infantil(evs_inf, caminho=saida_dir / "eventos_infantil_brasilia.json")

    if inc_ecoturismo and "ecoturismo_natureza" in metricas.detalhes_por_fonte:
        evs_eco = [e for e in eventos if e.get("fonte") == "ecoturismo_natureza"]
        if evs_eco:
            salvar_csv_ecoturismo(evs_eco, caminho=saida_dir / "eventos_ecoturismo_brasilia.csv")
            salvar_json_ecoturismo(evs_eco, caminho=saida_dir / "eventos_ecoturismo_brasilia.json")

    # Salva arquivos consolidados
    csv_p = salvar_csv_consolidado(eventos, destino=saida_dir / "eventos_consolidados_brasilia.csv")
    json_p = salvar_json_consolidado(eventos, destino=saida_dir / "eventos_consolidados_brasilia.json")
    print(f" • Catálogo unificado CSV gerado: {csv_p.name} (utf-8-sig)")
    print(f" • Catálogo unificado JSON gerado: {json_p.name}")

    if args.salvar_metricas:
        met_p = salvar_metricas_consolidadas(metricas, destino=saida_dir / "eventos_consolidados_metricas.json")
        print(f" • Relatório consolidado gerado: {met_p.name}")

    # Sincronização com Supabase
    if not args.sem_supabase and os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_SERVICE_KEY"):
        print(" • Sincronizando catálogo completo com Supabase...", end=" ", flush=True)
        try:
            total_sync = sincronizar_supabase_sympla(eventos, nome_tabela="eventos_brasilia")
            metricas.total_sincronizado_supabase = total_sync
            print(f"OK ({total_sync} registros atualizados)")
        except Exception as exc:
            print(f"Aviso: Sincronização remota ignorada ({exc})")

    print("\n✅ Orquestração concluída com sucesso!")


if __name__ == "__main__":
    main()
