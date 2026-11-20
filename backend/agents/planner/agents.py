"""Chamadas do Planejador aos outros agentes, com timeout, fallback e registro.

Os agentes do BSBora são módulos Python no mesmo processo (não serviços HTTP).
Por isso a concorrência usa asyncio.gather, o timeout usa asyncio.wait_for e os
agentes síncronos (Transporte e Financeiro) rodam em threads com asyncio.to_thread.

Se um agente falhar ou estourar o tempo, o resultado dele vira None e a falha é
registrada em AgentStatus; o Planejador segue com o que tiver.
"""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from decimal import Decimal
import logging
import time
from typing import Any

import httpx

from ...config import Settings
from ...contracts import SearchRequest
from ..contracts import (
    EventCandidate, EventsFilter, EventsResponse, FinancialRequest, FinancialResponse,
    FinancialRevisionConstraints, WeatherForecast,
)
from . import mocks
from .config import PlannerSettings
from .schemas import AgentStatus, PlanRequest, TransportEstimate, TransportLeg

logger = logging.getLogger("uvicorn.error")


@dataclass
class Chamada:
    """Uma chamada pendente a um agente: nome e fábrica da corrotina.

    fila limita quantas chamadas do mesmo agente rodam ao mesmo tempo; o tempo
    esperando na fila não conta para o timeout.
    """

    agente: str
    executar: Callable[[], Awaitable[Any]]
    fila: asyncio.Semaphore | None = None


class AgentGateway:
    def __init__(self, planner: PlannerSettings, client: httpx.AsyncClient | None = None,
                 settings: Settings | None = None, overrides: dict[str, Callable] | None = None):
        self.planner = planner
        self.client = client
        self._settings = settings
        # overrides permite que testes injetem um agente que falha ou demora.
        self.overrides = overrides or {}
        self._transport_lock = asyncio.Semaphore(planner.transport_concurrency)

    @property
    def settings(self) -> Settings:
        # Só carrega o backend/.env quando algum agente real for usado.
        if self._settings is None:
            self._settings = Settings.from_env()
        return self._settings

    def fonte(self, agente: str) -> str:
        return "mock" if self.planner.usa_mock(agente) and agente not in self.overrides else "real"

    # ------------------------------------------------------------ execução paralela

    async def em_paralelo(self, chamadas: list[Chamada]) -> tuple[list[Any], list[AgentStatus]]:
        """Executa as chamadas ao mesmo tempo e devolve (resultados, registros).

        A posição de cada resultado corresponde à da chamada; falhas viram None.
        """
        duracao = [0.0] * len(chamadas)

        async def com_timeout(i: int, chamada: Chamada):
            async def medir():
                inicio = time.perf_counter()
                try:
                    return await asyncio.wait_for(chamada.executar(), timeout=self.planner.agent_timeout_seconds)
                finally:
                    duracao[i] = time.perf_counter() - inicio

            if chamada.fila is None:
                return await medir()
            async with chamada.fila:
                return await medir()

        brutos = await asyncio.gather(*(com_timeout(i, c) for i, c in enumerate(chamadas)),
                                      return_exceptions=True)
        resultados, registros = [], []
        for i, (chamada, bruto) in enumerate(zip(chamadas, brutos)):
            ms = int(duracao[i] * 1000)
            fonte = self.fonte(chamada.agente)
            if isinstance(bruto, TimeoutError):
                detalhe = f"Sem resposta em {self.planner.agent_timeout_seconds:g}s."
                registros.append(AgentStatus(agente=chamada.agente, situacao="timeout", fonte=fonte,
                                             duracao_ms=ms, detalhe=detalhe))
                resultados.append(None)
            elif isinstance(bruto, BaseException):
                # A mensagem vai para o log; a resposta recebe só o tipo do erro.
                logger.warning("Agente %s falhou: %r", chamada.agente, bruto)
                registros.append(AgentStatus(agente=chamada.agente, situacao="falhou", fonte=fonte,
                                             duracao_ms=ms, detalhe=type(bruto).__name__))
                resultados.append(None)
            else:
                registros.append(AgentStatus(agente=chamada.agente, situacao="ok", fonte=fonte, duracao_ms=ms))
                resultados.append(bruto)
        return resultados, registros

    def _escolher(self, agente: str, real: Callable, mock: Callable) -> Callable:
        if agente in self.overrides:
            return self.overrides[agente]
        return mock if self.planner.usa_mock(agente) else real

    # ------------------------------------------------------------ agentes

    def rag(self, pedido: PlanRequest) -> Chamada:
        return Chamada("rag", lambda: self._escolher("rag", self._rag_real, mocks.rag)(pedido))

    def eventos(self, pedido: PlanRequest, *, execution_id: str | None = None,
                exclude_codigos: list[str] | None = None,
                restricoes: FinancialRevisionConstraints | None = None,
                ranking: list[str] | None = None) -> Chamada:
        teto = pedido.orcamento_centavos
        if restricoes is not None:
            if restricoes.participantes_a_manter != pedido.participantes:
                raise ValueError("A revisão deve manter os participantes originais.")
            if restricoes.custo_maximo_total_centavos is not None:
                teto = min(teto, restricoes.custo_maximo_total_centavos)
        filtros = EventsFilter(
            execution_id=execution_id, exclude_codigos=exclude_codigos or [],
            categorias=pedido.categorias, criancas=pedido.criancas, acessibilidade=pedido.acessibilidade,
            # Limite amplo: não excluir uma cobrança coletiva dividindo-a por pessoas.
            # O Financeiro aplica a incidência e o teto total após reunir todos os gastos.
            preco_maximo=Decimal(teto) / 100,
            data_desejada=pedido.data,
            checar_clima=False,  # o clima é consultado em paralelo pelo próprio Planejador
            limite=20,
        )
        return Chamada("eventos", lambda: self._escolher(
            "eventos", lambda f: self._eventos_real(f, ranking), mocks.eventos)(filtros))

    def clima(self, pedido: PlanRequest) -> Chamada:
        return Chamada("clima", lambda: self._escolher("clima", self._clima_real, mocks.clima)(pedido))

    def transporte(self, pedido: PlanRequest, candidato: EventCandidate) -> Chamada:
        fila = None if self.fonte("transporte") == "mock" else self._transport_lock
        return Chamada("transporte", lambda: self._escolher(
            "transporte", self._transporte_real, mocks.transporte)(pedido, candidato), fila)

    def financeiro(self, proposta: FinancialRequest) -> Chamada:
        return Chamada("financeiro", lambda: self._escolher(
            "financeiro", self._financeiro_real, mocks.financeiro)(proposta))

    # ------------------------------------------------------------ adaptadores reais

    async def _rag_real(self, pedido: PlanRequest) -> list[str]:
        from ...retrieval import search

        resultado = await search(SearchRequest(message=pedido.mensagem, preferred_dates=[pedido.data]),
                                 self.settings, self._client())
        return [match.codigo for match in resultado.matches]

    async def _eventos_real(self, filtros: EventsFilter, ranking: list[str] | None) -> EventsResponse:
        from ..events import EventsAgent

        resposta = await EventsAgent(self.settings).discover(filtros, self._client(), ranking_codigos=ranking)
        if resposta.status == "error":
            raise RuntimeError("; ".join(resposta.mensagens_aviso) or "Agente de Eventos retornou erro.")
        return resposta

    async def _clima_real(self, pedido: PlanRequest) -> WeatherForecast:
        from ..weather import get_weather_forecast

        return await get_weather_forecast(pedido.origem, pedido.data, self._client())

    async def _transporte_real(self, pedido: PlanRequest, candidato: EventCandidate) -> TransportEstimate:
        # Import tardio mantém a avaliação financeira independente de requests.
        from ..transport import calcular_transporte

        # O Nominatim costuma não encontrar os endereços completos do catálogo
        # (ex.: "SDS Bloco C, Edifício..."), mas encontra a Região Administrativa.
        # Por isso a RA é o destino; a distância fica aproximada ao centro da RA.
        regiao = candidato.regiao_administrativa
        destino = regiao if regiao and regiao != "Não informada" else (candidato.endereco or regiao)
        resposta = await asyncio.to_thread(calcular_transporte, pedido.meio_transporte,
                                           pedido.participantes, pedido.origem, destino, pedido.data.isoformat())
        if "erro" in resposta:
            raise RuntimeError(resposta["erro"])
        # O contrato novo já devolve centavos para o grupo inteiro. No ônibus,
        # calcular_onibus ainda calcula uma tarifa por pessoa para apenas um trecho.
        # Nos demais meios, o módulo já usa a distância de ida e volta.
        custo = resposta.get("custo_total_centavos")
        if resposta["meio"] == "onibus":
            trechos = [TransportLeg(
                sentido=sentido, valor_centavos=custo, incidencia="grupo", tipo_valor="estimado",
                fonte="Agente de Transporte: tarifa de um trecho para o grupo.",
                observacao=(resposta.get("aviso") or "") + (
                    " Volta estimada com a mesma tarifa da ida." if sentido == "volta" else ""),
            ) for sentido in ("ida", "volta")]
        else:
            trechos = [TransportLeg(
                sentido="ida_e_volta", valor_centavos=custo, incidencia="grupo", tipo_valor="estimado",
                fonte="Agente de Transporte: estimativa de ida e volta para o grupo, incluindo os veículos necessários.",
                observacao=resposta.get("aviso"),
            )]
        return TransportEstimate(
            meio=resposta["meio"], distancia_km=resposta.get("distancia_ida_km"),
            tempo_estimado_min=resposta.get("tempo_estimado_min"),
            trechos=trechos,
        )

    async def _financeiro_real(self, proposta: FinancialRequest) -> FinancialResponse:
        from ..financial import FinancialAgent

        return await asyncio.to_thread(FinancialAgent().evaluate, proposta)

    def _client(self) -> httpx.AsyncClient:
        if self.client is None:
            raise RuntimeError("Agentes reais precisam de um httpx.AsyncClient.")
        return self.client
