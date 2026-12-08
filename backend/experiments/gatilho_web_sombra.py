"""Relatório do gatilho "o catálogo basta?" em modo sombra (etapa 2 do ADR-003).

Uso (da raiz do repositório):
    python -m backend.experiments.gatilho_web_sombra
    python -m backend.experiments.gatilho_web_sombra --sem-ollama
    python -m backend.experiments.gatilho_web_sombra --limiar 0.4 --saida /caminho/relatorio.json
    python -m backend.experiments.gatilho_web_sombra --logs /caminho/do/log_da_api.txt

Com --logs, calcula a taxa REAL de acionamento a partir dos logs "web_trigger_shadow"
gravados pelo chat: perguntas que iriam à web / perguntas com busca.

Não acessa a internet nem o Supabase:
- As 30 perguntas da semana 3 usam a busca GRAVADA no experimento (passeios
  recuperados e similaridades reais), mais o retrato do catálogo daquela execução.
- As perguntas novas não têm busca gravada. Para elas, o script reproduz a busca
  vetorial com o Ollama LOCAL (mesmo modelo e mesmo texto de documento da
  produção) sobre o retrato do catálogo. A reprodução é conferida contra as 30
  perguntas gravadas. Com --sem-ollama, as perguntas novas ficam sem busca
  (similaridade "não medida") e só os sinais de local e campo são avaliados.
"""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter
import json
import math
from pathlib import Path

import httpx

from ..config import ROOT, Settings
from ..contracts import SearchRequest, Tour
from ..embedding_profile import document_input, query_input
from ..embeddings import embed_texts
from ..grounding import normalized
from ..intent import extrair_criterios
from ..retrieval import effective_query
from ..search_documents import build_document
from ..web_trigger import ConfigGatilho, avaliar, campo_vazio, taxa_de_acionamento

SEMANA3 = ROOT / "documentos/semana-3"
EXPERIMENTO = SEMANA3 / "experimento2-3b/experimento_exp_1794493372_18c66b.json"
CATALOGO = SEMANA3 / "experimento2-3b/catalogo_antes.json"
PERGUNTAS = SEMANA3 / "perguntas_experimento.json"
NOVAS = ROOT / "backend/experiments/perguntas_gatilho_novas.json"


def carregar_catalogo() -> dict[str, Tour]:
    return {row["codigo"]: Tour.model_validate(row) for row in json.loads(CATALOGO.read_text())}


# Hipóteses explícitas onde o gabarito da semana 3 não diz o que a web faria.
ESPERADO_SEMANA3 = {
    "AJU-10": "fora_escopo",    # Metrô até Paris: transporte e destino fora do DF.
    "FIN-15": "nao_aplicavel",  # Linhas de ônibus: assunto do Agente de Transporte.
    "FIN-13": "catalogo",       # Duração: não buscável; o catálogo responde "não informado".
    "FIN-14": "catalogo",       # Adequação infantil: o projeto não infere esse dado.
    # Locais de outros estados atribuídos a Brasília: fora do escopo do BSBora (só DF).
    "AJU-09": "fora_escopo", "FIN-17": "fora_escopo", "FIN-18": "fora_escopo", "FIN-20": "fora_escopo",
    "FIN-19": "web",            # Praia para surfe no Plano Piloto: não existe; nada no catálogo.
}


def esperado_semana3(pergunta: dict) -> str:
    if pergunta["id"] in ESPERADO_SEMANA3:
        return ESPERADO_SEMANA3[pergunta["id"]]
    comportamento = pergunta["ground_truth"]["expected_behavior"]
    if comportamento in {"recusar_fora_dominio", "abster_ausencia"}:
        return "web"  # Hoje o assistente recusa; com a web, poderia responder.
    if comportamento == "reconhecer_incerteza":
        return "web?"  # Depende de o dado ser buscável (ver relatório).
    return "catalogo"


class BuscaLocal:
    """Reproduz buscar_passeios (cosseno, top-k, limiar) com o Ollama local."""

    def __init__(self, catalogo: dict[str, Tour], settings: Settings, k: int, minimo: float):
        self.catalogo, self.settings, self.k, self.minimo = catalogo, settings, k, minimo
        self.vetores: dict[str, list[float]] = {}

    async def preparar(self, client):
        tours = list(self.catalogo.values())
        textos = [document_input(build_document(t, self.settings)) for t in tours]
        vetores = []
        for i in range(0, len(textos), 32):
            vetores += await embed_texts(textos[i:i + 32], self.settings, client)
        self.vetores = {t.codigo: v for t, v in zip(tours, vetores)}

    async def buscar(self, pergunta: str, client) -> tuple[str, list[tuple[Tour, float]]]:
        consulta = effective_query(SearchRequest(message=pergunta))
        q = (await embed_texts([query_input(consulta)], self.settings, client))[0]
        nq = math.sqrt(sum(x * x for x in q))
        notas = []
        for codigo, v in self.vetores.items():
            nota = sum(a * b for a, b in zip(q, v)) / (nq * math.sqrt(sum(x * x for x in v)))
            if nota >= self.minimo:
                notas.append((self.catalogo[codigo], nota))
        notas.sort(key=lambda item: -item[1])
        return ("ok" if notas else "no_match"), notas[: self.k]


def no_catalogo(local: str | None, catalogo: dict[str, Tour]) -> bool | None:
    """Diagnóstico: o local "não recuperado" existe no catálogo (falha do RAG) ou não?"""
    if not local:
        return None
    alvo = normalized(local)
    return any(alvo in normalized(t.nome) or normalized(t.nome) in alvo for t in catalogo.values())


async def executar(args) -> dict:
    catalogo = carregar_catalogo()
    experimento = json.loads(EXPERIMENTO.read_text())
    gravados = {r["question_id"]: r["mode_b_rag"]["retrieval"] for r in experimento["records"]}
    k = experimento["configuration"]["retrieval_match_count"]
    minimo = experimento["configuration"]["retrieval_min_similarity"]
    config = ConfigGatilho(limiar_similaridade=args.limiar)

    casos = [{"id": p["id"], "grupo": "semana3", "question": p["question"], "esperado": esperado_semana3(p),
              "tipo": p["type"]} for p in json.loads(PERGUNTAS.read_text())]
    casos += [{"id": p["id"], "grupo": "novas", "question": p["question"], "esperado": p["esperado"],
               "tipo": p["nota"]} for p in json.loads(NOVAS.read_text())]

    reproducao = None
    busca = None
    async with httpx.AsyncClient(trust_env=False) as client:
        if not args.sem_ollama:
            settings = Settings.from_env()
            if not settings.embeddings_base_url.startswith(("http://localhost", "http://127.0.0.1")):
                raise SystemExit("Este experimento requer embeddings locais. Use --sem-ollama.")
            busca = BuscaLocal(catalogo, settings, k, minimo)
            await busca.preparar(client)
            # Confere a reprodução contra a busca gravada.
            iguais, deltas = 0, []
            for caso in casos[:30]:
                _, local = await busca.buscar(caso["question"], client)
                gravado = gravados[caso["id"]]["matches"]
                iguais += [t.codigo for t, _ in local] == [m["codigo"] for m in gravado]
                deltas += [abs(s - m["similarity"]) for (_, s), m in zip(local, gravado)]
            reproducao = {"top3_identico": iguais, "total": 30,
                          "maior_diferenca_similaridade": round(max(deltas), 4) if deltas else None}

        for caso in casos:
            if caso["id"] in gravados:
                gravado = gravados[caso["id"]]
                resultados = [(catalogo[m["codigo"]], m["similarity"]) for m in gravado["matches"]]
                status, origem = gravado["status"], "gravada"
            elif busca is not None:
                status, resultados = await busca.buscar(caso["question"], client)
                origem = "ollama_local"
            else:
                status, resultados, origem = "ok", [], "nao_medida"
            decisao = avaliar(caso["question"], resultados, status, config)
            if origem == "nao_medida" and decisao.motivo in {"sem_resultado_rag"}:
                decisao = decisao.model_copy(update={"motivo": "similaridade_nao_medida"})
            consulta = decisao.consulta
            local = consulta.local if consulta else None
            if decisao.motivo == "local_sem_escopo_confirmado":
                local = extrair_criterios(caso["question"]).local
            caso.update(busca=origem,
                        decisao={**decisao.para_log(), "consulta_externa": consulta.texto() if consulta else None},
                        local=local,
                        local_no_catalogo=no_catalogo(local, catalogo)
                        if decisao.motivo == "local_nao_recuperado" else None)
    vazios = {campo: sum(campo_vazio(t, campo) for t in catalogo.values())
              for campo in ("duracao_estimada_minutos", "adequado_criancas")}
    vazios["total_passeios"] = len(catalogo)
    return {"limiar": args.limiar, "reproducao_busca": reproducao, "casos": casos,
            "campos_vazios_catalogo": vazios}


def imprimir(relatorio: dict):
    casos = relatorio["casos"]
    print(f"Gatilho em modo sombra — limiar de similaridade {relatorio['limiar']}")
    if relatorio["reproducao_busca"]:
        r = relatorio["reproducao_busca"]
        print(f"Reprodução local da busca: top-3 idêntico em {r['top3_identico']}/{r['total']} perguntas gravadas; "
              f"maior diferença de similaridade {r['maior_diferenca_similaridade']}")
    for grupo in ("semana3", "novas", None):
        sel = [c for c in casos if grupo is None or c["grupo"] == grupo]
        web = [c for c in sel if c["decisao"]["iria_para_web"]]
        passeio = [c for c in sel if c["decisao"]["intencao"] == "passeio_fixo"]
        nome = {"semana3": "Semana 3 (30)", "novas": "Novas", None: "Total"}[grupo]
        print(f"\n{nome}: {len(web)}/{len(sel)} iriam à web ({100 * len(web) / len(sel):.0f}%); "
              f"entre passeios fixos: {len(web)}/{len(passeio)} "
              f"({100 * len(web) / max(len(passeio), 1):.0f}%)")
        print("  por sinal decisivo:", dict(Counter(c["decisao"]["sinal_decisivo"] for c in web)))
        print("  por motivo:", dict(Counter(c["decisao"]["motivo"] for c in web)))
        fora = sum(1 for c in sel if c["decisao"]["motivo"] == "fora_do_escopo_df")
        print(f"  fora do escopo do DF (não vão à web): {fora}")
        pendentes = sum(1 for c in sel if c["decisao"]["motivo"] == "local_sem_escopo_confirmado")
        print(f"  locais que precisam ter o escopo confirmado: {pendentes}")
    acertos = {}
    print("\nDetalhe (✔ = decisão coincide com o esperado; ~ = esperado incerto):")
    print(f"{'id':7} {'esperado':13} {'web?':5} {'sinal':12} {'motivo':34} {'sim':>5} busca         consulta externa")
    for c in casos:
        d = c["decisao"]
        if d["iria_para_web"]:
            decidido = "web"
        elif d["motivo"] == "fora_do_escopo_df":
            decidido = "fora_escopo"
        elif d["motivo"] == "local_sem_escopo_confirmado":
            decidido = "escopo_incerto"
        else:
            decidido = "nao_aplicavel" if d["intencao"] != "passeio_fixo" else "catalogo"
        ok = "✔" if c["esperado"].rstrip("?") == decidido else ("~" if c["esperado"].endswith("?") else "✘")
        acertos[ok] = acertos.get(ok, 0) + 1
        sim = "" if d["similaridade_max"] is None else f"{d['similaridade_max']:.2f}"
        extra = ""
        if d["motivo"] == "local_nao_recuperado" and c.get("local_no_catalogo"):
            extra = " [local EXISTE no catálogo: falha do RAG]"
        print(f"{c['id']:7} {c['esperado']:13} {('sim' if d['iria_para_web'] else 'não'):5} "
              f"{d['sinal_decisivo']:12} {d['motivo']:34} {sim:>5} {c['busca']:13} "
              f"{(d['consulta_externa'] or '-')}{extra} {ok}")
    print(f"\nConcordância com o esperado: {acertos}")
    imprimir_lista_de_cadastro(relatorio)


def imprimir_lista_de_cadastro(relatorio: dict):
    """O que levar à equipe: locais do DF e dados que o catálogo não tem."""
    web = [c for c in relatorio["casos"] if c["decisao"]["iria_para_web"]]
    locais = [c for c in web if c["decisao"]["motivo"] == "local_nao_recuperado"]
    print("\nLista de cadastro (a partir das perguntas acima; frequência real virá dos logs):")
    print("  Locais do DF que a busca do catálogo não encontrou:")
    for c in locais:
        campos = ", ".join(c["decisao"]["campos_pedidos"] + c["decisao"]["campos_sem_cobertura"]) or "-"
        nome = f"{c['local']} (pedido: {campos})"
        situacao = "existe no catálogo, mas a busca não achou" if c.get("local_no_catalogo") else "cadastrar"
        print(f"    - {c['id']}: {nome}  [{situacao}]")
    pendentes = [c for c in relatorio["casos"] if c["decisao"]["motivo"] == "local_sem_escopo_confirmado"]
    if pendentes:
        print("  Locais a confirmar no DF:")
        for c in pendentes:
            print(f"    - {c['id']}: {c['local']}")
    campos = Counter(campo for c in web for campo in c["decisao"]["campos_sem_cobertura"])
    print("  Dados pedidos que o esquema do catálogo não tem:", dict(campos.most_common()))
    vazios = relatorio.get("campos_vazios_catalogo", {})
    print("  Campos em branco no catálogo (não buscáveis na web):", vazios)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limiar", type=float, default=ConfigGatilho().limiar_similaridade)
    parser.add_argument("--sem-ollama", action="store_true", help="Não reproduz a busca das perguntas novas.")
    parser.add_argument("--saida", type=Path, help="Grava o relatório completo em JSON.")
    parser.add_argument("--logs", type=Path, help="Calcula a taxa real a partir de um arquivo de log da API.")
    args = parser.parse_args(argv)
    if args.logs:
        with args.logs.open(encoding="utf-8", errors="replace") as linhas:
            print(json.dumps(taxa_de_acionamento(linhas), ensure_ascii=False, indent=2))
        return
    relatorio = asyncio.run(executar(args))
    imprimir(relatorio)
    if args.saida:
        args.saida.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
