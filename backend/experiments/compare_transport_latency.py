"""Mede as duas rotas HTTP do Planejador com mapas simulados, sem tráfego externo."""

import argparse
import asyncio
from collections import Counter
from contextlib import nullcontext, redirect_stdout
from io import BytesIO, StringIO
import json
import logging
from math import ceil
from pathlib import Path
import platform
from statistics import median
from threading import Event, Lock
from time import perf_counter, sleep
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from PIL import Image
import requests

from backend.agents import transport
from backend.agents.financial import FinancialAgent
from backend.agents.planner import mocks
from backend.agents.planner.server import create_app
from backend.agents.planner.config import PlannerSettings
from backend.config import Settings

PREFIXO = "/api/agents/planner"
CENARIOS = [
    ("planejar", "texto", "normal"),
    ("planejar", "coordenadas", "normal"),
    ("planejar-com-cartaz", "texto", "normal"),
    ("planejar-com-cartaz", "coordenadas", "normal"),
    ("planejar", "coordenadas", "lento"),
    ("planejar-com-cartaz", "coordenadas", "indisponivel"),
]
COORD_ORIGEM = (-15.8333, -48.0567)
ESPERA_GEO = 0.18
ESPERA_OSRM = 0.21


class MapasSimulados:
    def __init__(self, condicao):
        self.condicao = condicao
        self.chamadas = Counter()
        self.pendentes = 0
        self.canceladas = 0
        self.respondeu = Event()
        self._lock = Lock()

    def resposta(self, url):
        host = httpx.URL(url).host
        if host == "nominatim.openstreetmap.org":
            lat, lon = COORD_ORIGEM
            return "nominatim", 200, [{"lon": str(lon), "lat": str(lat)}], ESPERA_GEO
        if host != "router.project-osrm.org":
            raise AssertionError(f"Destino inesperado no ensaio: {host}")
        if self.condicao == "indisponivel":
            return "osrm", 503, {}, ESPERA_OSRM
        dados = {"code": "Ok", "routes": [{"distance": 14700, "duration": 1080}]}
        espera = 5 if self.condicao == "lento" else ESPERA_OSRM
        return "osrm", 200, dados, espera

    async def assincrona(self, request):
        agente, status, dados, espera = self.resposta(request.url)
        self.chamadas[agente] += 1
        self.pendentes += 1
        try:
            await asyncio.sleep(espera)
        except asyncio.CancelledError:
            self.canceladas += 1
            raise
        finally:
            self.pendentes -= 1
        return httpx.Response(status, json=dados)

    def sincrona(self, url, **kwargs):
        agente, status, dados, espera = self.resposta(url)
        with self._lock:
            self.chamadas[agente] += 1
            self.pendentes += 1
        try:
            if agente == "osrm" and self.condicao == "lento":
                # Libera a thread anterior após registrar se ela sobreviveu ao HTTP.
                self.respondeu.wait(espera)
            else:
                sleep(espera)
        finally:
            with self._lock:
                self.pendentes -= 1
        resposta = requests.Response()
        resposta.status_code = status
        resposta.url = url
        resposta._content = json.dumps(dados).encode()
        return resposta


class Registros(logging.Handler):
    def __init__(self):
        super().__init__()
        self.eventos = []

    def emit(self, registro):
        try:
            self.eventos.append(json.loads(registro.getMessage()))
        except json.JSONDecodeError:
            pass


def medir(rota, origem, condicao, imagem, legado):
    mapas = MapasSimulados(condicao)
    avaliar = FinancialAgent.evaluate
    instantes = []
    logs = Registros()
    logger = logging.getLogger("uvicorn.error")
    nivel = logger.level
    logger.setLevel(logging.INFO)
    logger.addHandler(logs)

    def marcar_avaliacao(agente, proposta):
        resultado = avaliar(agente, proposta)
        instantes.append((perf_counter(), resultado.total_centavos is not None))
        return resultado

    prazo = 10 if condicao == "normal" else 1.6
    configuracao = PlannerSettings(
        agents_mode="real", mock_agents=frozenset({"rag", "eventos", "clima"}), llm_mode="fake",
        max_candidates=3, max_revision_rounds=0, transport_concurrency=3, agent_timeout_seconds=prazo,
    )
    app = create_app(configuracao, transport=httpx.MockTransport(mapas.assincrona))
    app.state.settings = Settings(catalog_source="demo")
    pedido = {
        "mensagem": "Quero um passeio", "origem": "Taguatinga", "data": "2027-01-15",
        "orcamento_centavos": 8000, "participantes": 1, "meio_transporte": "onibus",
    }
    if origem == "coordenadas":
        pedido.update(origem="Minha localização atual", coordenadas_origem=COORD_ORIGEM)

    parametros = {"json": pedido} if rota == "planejar" else {
        "data": {"pedido": json.dumps(pedido)}, "files": {"cartaz": ("cartaz.png", imagem, "image/png")},
    }
    if legado:
        transport._CACHE_COORDENADAS.clear()
    simulacao_legada = patch.object(transport.requests, "get", mapas.sincrona) if legado else nullcontext()
    try:
        with simulacao_legada, patch.object(FinancialAgent, "evaluate", marcar_avaliacao):
            with TestClient(app) as client:
                inicio = perf_counter()
                try:
                    resposta = client.post(f"{PREFIXO}/{rota}?resposta_rapida=true", **parametros)
                    tempo_http = perf_counter() - inicio
                    pendentes = mapas.pendentes
                    iniciadas = dict(mapas.chamadas)
                finally:
                    mapas.respondeu.set()
    finally:
        logger.removeHandler(logs)
        logger.setLevel(nivel)

    resposta.raise_for_status()
    corpo = resposta.json()
    request_id = corpo["observability"]["request_id"]
    transportes = [e for e in logs.eventos if e.get("request_id") == request_id
                   and e.get("event") == "planner_agente" and e.get("agente") == "transporte"]
    avaliacoes = [a["resultado"] for a in corpo["avaliacoes_financeiras"]]
    esperado = 3 if rota == "planejar" else 1
    assert len(transportes) == len(avaliacoes) == esperado, corpo
    completas = [instante - inicio for instante, completa in instantes if completa]
    return {
        "request_id": request_id,
        "http_s": tempo_http,
        "primeira_avaliacao_s": min(instante - inicio for instante, _ in instantes),
        "primeira_completa_s": min(completas) if completas else None,
        "transportes": transportes,
        "chamadas_ate_resposta": iniciadas,
        "chamadas_apos_encerramento": dict(mapas.chamadas),
        "chamadas_ativas_na_resposta": pendentes,
        "chamadas_canceladas": mapas.canceladas,
        "resultado_financeiro": [[a["status"], a["total_centavos"], a["totais_por_categoria_centavos"]["transporte"]]
                                 for a in avaliacoes],
        "rotas_completas": [[s["transporte"]["distancia_km"], s["transporte"]["tempo_estimado_min"]]
                           for s in corpo["sugestoes"] if s["transporte"] is not None],
        "avisou_falha_transporte": any("Agente Transporte indisponível" in msg for msg in corpo["avisos"]),
    }


def distribuir(valores):
    ordenados = sorted(v for v in valores if v is not None)
    if not ordenados:
        return None
    return {"n": len(ordenados), "mediana": round(median(ordenados), 4),
            "p95": round(ordenados[ceil(0.95 * len(ordenados)) - 1], 4)}


def resumir(amostras):
    transportes = [t for a in amostras for t in a["transportes"]]
    financas = [f for a in amostras for f in a["resultado_financeiro"]]
    rede = Counter()
    for amostra in amostras:
        rede.update(amostra["chamadas_apos_encerramento"])
    return {
        "n": len(amostras),
        "transporte_s": distribuir([(t.get("total_ms", t["fila_ms"] + t["duracao_ms"])) / 1000 for t in transportes]),
        "http_s": distribuir([a["http_s"] for a in amostras]),
        "primeira_avaliacao_s": distribuir([a["primeira_avaliacao_s"] for a in amostras]),
        "primeira_completa_s": distribuir([a["primeira_completa_s"] for a in amostras]),
        "http_com_custo_completo_ate_5s": sum(a["http_s"] <= 5 and a["primeira_completa_s"] is not None for a in amostras),
        "chamadas_totais": dict(rede),
        "chamadas_ativas_na_resposta": sum(a["chamadas_ativas_na_resposta"] for a in amostras),
        "chamadas_canceladas": sum(a["chamadas_canceladas"] for a in amostras),
        "estimativas_completas": sum(f[2] is not None for f in financas),
        "estimativas_total": len(financas),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saida", type=Path, required=True)
    parser.add_argument("--amostras", type=int, default=5)
    args = parser.parse_args()
    if args.amostras < 1:
        parser.error("--amostras deve ser positivo")

    imagem = BytesIO()
    Image.new("RGB", (8, 8), "white").save(imagem, format="PNG")
    candidatos = [
        item.model_copy(update={"latitude": -15.80 - i * 0.01, "longitude": -47.90 - i * 0.01})
        for i, item in enumerate(mocks.CANDIDATOS_MOCK[:3])
    ]
    legado = hasattr(transport, "_CACHE_COORDENADAS")
    resultados = []
    with patch.object(mocks, "CANDIDATOS_MOCK", candidatos), redirect_stdout(StringIO()):
        for rota, origem, condicao in CENARIOS:
            amostras = [medir(rota, origem, condicao, imagem.getvalue(), legado) for _ in range(args.amostras)]
            resultados.append({"rota": rota, "origem": origem, "provedor": condicao,
                              "resumo": resumir(amostras), "amostras": amostras})
    dados = {"versao": "anterior" if legado else "nova", "sistema": platform.platform(),
             "python": platform.python_version(), "httpx": httpx.__version__, "resultados": resultados}
    args.saida.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
