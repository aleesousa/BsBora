"""Chamadas do Planejador aos outros agentes, com timeout, fallback e registro.

Os agentes do BSBora são módulos Python no mesmo processo (não serviços HTTP).
Por isso a concorrência usa asyncio.gather, o timeout usa asyncio.wait_for e os
agentes síncronos (Transporte e Financeiro) rodam em threads com asyncio.to_thread.

Se um agente falhar ou estourar o tempo, o resultado dele vira None e a falha é
registrada em AgentStatus; o Planejador segue com o que tiver.
"""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date, datetime, time as time_of_day, timedelta
from decimal import Decimal
import re
import time
from typing import Any, Literal

import httpx

from ...config import Settings
from ...contracts import Period, SearchRequest
from ...intent import PEDIDO_COBERTO_COM_CHUVA, REGIOES, extrair_criterios, pede_parque_com_previsao
from ...planning import normalized
from ..contracts import (
    EventCandidate, EventsFilter, EventsResponse, FinancialRequest, FinancialResponse,
    FinancialRevisionConstraints, WeatherForecast,
)
from . import mocks
from .config import PlannerSettings
from .leitura_cartaz import SessaoAvaliada
from .observability import registrar
from .schemas import AgentStatus, PlanRequest, TransportEstimate, TransportLeg

DestinoTransporte = tuple[str | None, tuple[float, float] | None]

NOMES_REGIOES = "|".join(re.escape(regiao) for regiao in sorted(REGIOES, key=len, reverse=True))
REGIAO_DESTINO = re.compile(rf"\b(?:em|no|na|nos|nas|para|perto de) ({NOMES_REGIOES})\b")
ORIGEM_EXPLICITA = re.compile(
    rf"\b(?:saindo|partindo|saida) (?:de|do|da|dos|das) (?:{NOMES_REGIOES})\b"
)


def aceita_coberto_com_chuva(pedido: PlanRequest) -> bool:
    return (
        pedido.ambiente is None
        and PEDIDO_COBERTO_COM_CHUVA.search(normalized(pedido.mensagem)) is not None
        and filtros_eventos(pedido).ambiente == "aberto"
    )


def regiao_destino(pedido: PlanRequest) -> str | None:
    if pedido.regiao:
        return pedido.regiao
    if destino := REGIAO_DESTINO.search(normalized(pedido.mensagem)):
        return REGIOES[destino[1]]
    return None


def periodo_pedido(texto: str) -> Period | None:
    periodos = re.findall(r"\b(?:a|de|pela|durante a) (manha|tarde|noite)\b", normalized(texto))
    return periodos[0] if len(set(periodos)) == 1 else None


# ------------------------------------------------------------ pergunta com cartaz (Semana 5)

# "18h", "18h30", "18 h", "18:30", "18 horas". Exige h/horas/":" para não confundir com valores.
_HORA = r"([01]?\d|2[0-3])(?:\s?h(?:oras?)?(?:\s?([0-5]\d))?|:([0-5]\d))(?![\d:])"
_SAIR_APOS = re.compile(
    r"\b(?:depois (?:d?as|da|de)|apos (?:as|a)?|a partir (?:d?as|da|de)|"
    r"\bsair(?: as| a)?|\bsaio(?: as| a)?|livre (?:as|a partir das))\s*" + _HORA
)
_VOLTAR_ATE = re.compile(
    r"\b(?:voltar|volto|retornar|chegar em casa|estar em casa)\s+(?:ate|antes d?as?)\s*(?:as\s*)?" + _HORA
)
# Só aceita valor com "R$" ou seguido de "reais", para não ler "sair 18h" como dinheiro.
_REAIS = r"(\d{1,3}(?:\.\d{3})+|\d{1,6})(?:,(\d{2}))?"
_VALOR = re.compile(rf"\br\$\s?{_REAIS}(?![\d.,]\d)|\b{_REAIS}\s?reais\b")


@dataclass(frozen=True)
class Disponibilidade:
    """Janela que a pessoa informou na pergunta. None = não informado."""

    sair_apos: time_of_day | None = None
    voltar_ate: time_of_day | None = None


def _hora(match: re.Match) -> time_of_day:
    hora, minutos_h, minutos_dois_pontos = match.groups()
    return time_of_day(int(hora), int(minutos_h or minutos_dois_pontos or 0))


def extrair_disponibilidade(mensagem: str) -> Disponibilidade:
    """Lê frases como "só posso sair depois das 18h" e "preciso voltar até 22h"."""
    texto = normalized(mensagem)
    saida = [_hora(m) for m in _SAIR_APOS.finditer(texto)]
    volta = [_hora(m) for m in _VOLTAR_ATE.finditer(texto)]
    # Mais de um horário diferente para a mesma restrição é ambíguo: não chuta.
    return Disponibilidade(
        sair_apos=saida[0] if len(set(saida)) == 1 else None,
        voltar_ate=volta[0] if len(set(volta)) == 1 else None,
    )


MARGEM_CHEGADA_MIN = 10


def hhmm(horario: time_of_day) -> str:
    return f"{horario:%H}h" if horario.minute == 0 else f"{horario:%Hh%M}"


def avaliar_sessoes(sessoes: list[time_of_day], disponibilidade: Disponibilidade, tempo_min: int | None,
                    dia: date) -> tuple[time_of_day | None, list[SessaoAvaliada]]:
    """Marca cada sessão como compatível e escolhe a primeira que permite chegar a tempo."""
    avaliadas: list[SessaoAvaliada] = []
    sair, voltar = disponibilidade.sair_apos, disponibilidade.voltar_ate
    for sessao in sorted(sessoes):
        motivo, compativel = "Compatível com a disponibilidade informada.", True
        if sair is not None and sessao <= sair:
            motivo, compativel = f"Começa antes de você poder sair ({hhmm(sair)}).", False
        elif voltar is not None and sessao >= voltar:
            motivo, compativel = f"Começa depois do horário em que você precisa voltar ({hhmm(voltar)}).", False
        elif sair is not None:
            partida = datetime.combine(dia, sair)
            limite = datetime.combine(dia, sessao) - timedelta(minutes=MARGEM_CHEGADA_MIN)
            if tempo_min is None:
                if partida > limite:
                    motivo, compativel = f"Começa logo depois do horário de saída ({hhmm(sair)}).", False
                else:
                    motivo = "Começa depois do horário de saída; o tempo de deslocamento não foi estimado."
            else:
                chegada = partida + timedelta(minutes=tempo_min)
                motivo = f"Saindo às {hhmm(sair)}, a chegada estimada é {hhmm(chegada.time())}."
                if chegada > limite:
                    motivo += f" Assim, não sobram {MARGEM_CHEGADA_MIN} minutos antes da sessão."
                    compativel = False
        avaliadas.append(SessaoAvaliada(horario=sessao, compativel=compativel, motivo=motivo))
    escolhida = next((s.horario for s in avaliadas if s.compativel), None)
    return escolhida, avaliadas


def orcamento_da_mensagem(mensagem: str) -> int | None:
    """Valor em centavos escrito na pergunta ("tenho R$ 50", "35 reais"). Ambíguo → None."""
    valores = {
        int((m[1] or m[3]).replace(".", "")) * 100 + int(m[2] or m[4] or 0)
        for m in _VALOR.finditer(normalized(mensagem))
    }
    return valores.pop() if len(valores) == 1 else None


def orcamento_efetivo(pedido: PlanRequest) -> int:
    """Mesma regra do chat (chat_planner.py): o menor entre o saldo enviado e o valor da pergunta."""
    da_mensagem = orcamento_da_mensagem(pedido.mensagem)
    return pedido.orcamento_centavos if da_mensagem is None else min(pedido.orcamento_centavos, da_mensagem)


def filtros_eventos(pedido: PlanRequest, *, execution_id: str | None = None,
                    exclude_codigos: list[str] | None = None, ambiente: Literal["aberto", "coberto"] | None = None,
                    restricoes: FinancialRevisionConstraints | None = None) -> EventsFilter:
    teto = pedido.orcamento_centavos
    if restricoes is not None:
        if restricoes.participantes_a_manter != pedido.participantes:
            raise ValueError("A revisão deve manter os participantes originais.")
        if restricoes.custo_maximo_total_centavos is not None:
            teto = min(teto, restricoes.custo_maximo_total_centavos)
    texto = ORIGEM_EXPLICITA.sub("", normalized(pedido.mensagem))
    criterios = extrair_criterios(re.sub(r"\b(?:ao )?ar livre\b", "", texto))
    parque_com_previsao = pede_parque_com_previsao(texto)
    alternativa_coberta = parque_com_previsao and PEDIDO_COBERTO_COM_CHUVA.search(texto)
    ambiente_inferido = "aberto" if alternativa_coberta or re.search(r"\b(?:ao )?ar livre\b", texto) else criterios.ambiente
    cinema = bool(re.search(r"\b(?:cinemas?|cine|filmes?)\b", texto))
    horario = re.search(r"\b(?:as|das) ([01]?\d|2[0-3])(?:h([0-5]\d)?|:([0-5]\d))\b", texto)
    duracao = re.search(r"\b(?:duracao de|dure|no maximo|ate) (\d+\s*(?:h|horas?|min|minutos?)\b|meia hora\b)", texto)
    acesso = re.search(r"\b(rampas?|banheiro acessivel|cadeira de rodas|cadeirantes?|mobilidade reduzida|acessibilidade)\b", texto)
    acessibilidade = acesso[1] if acesso else None
    if acessibilidade in ("cadeirante", "cadeirantes"):
        acessibilidade = "cadeira de rodas"
    elif acessibilidade == "rampas":
        acessibilidade = "rampa"
    if "pessoas_com_deficiencia" in criterios.publico and acessibilidade is None:
        acessibilidade = "acessibilidade"
    somente_parques = parque_com_previsao and not (ambiente == "coberto" and alternativa_coberta)
    categorias = pedido.categorias or (["entretenimento"] if cinema else criterios.tipos)
    if parque_com_previsao and not pedido.categorias:
        categorias = []
    return EventsFilter(
        execution_id=execution_id, exclude_codigos=exclude_codigos or [],
        query=pedido.mensagem[:500], regiao=regiao_destino(pedido), categorias=categorias,
        criancas=pedido.criancas if pedido.criancas is not None else "criancas" in criterios.publico,
        acessibilidade=pedido.acessibilidade or acessibilidade,
        ambiente=ambiente or pedido.ambiente or ambiente_inferido,
        entrada_gratuita=bool(criterios.gratuito), somente_cinema=cinema,
        somente_parques=somente_parques,
        periodo=periodo_pedido(texto),
        periodos_ocupados=pedido.periodos_ocupados,
        sessao_horario=f"{int(horario[1]):02d}:{horario[2] or horario[3] or '00'}" if cinema and horario else None,
        duracao_maxima_minutos=extrair_criterios(duracao[1]).duracao_maxima_minutos if duracao else None,
        # O Financeiro aplica o teto ao grupo após reunir os gastos.
        preco_maximo=Decimal(teto) / 100,
        data_desejada=pedido.data,
        checar_clima=False,
        limite=50,
    )


@dataclass
class Chamada:
    """Uma chamada pendente a um agente: nome e fábrica da corrotina.

    fila limita quantas chamadas do mesmo agente rodam ao mesmo tempo; o tempo
    esperando na fila não conta para o timeout. log_extras entra no registro
    planner_agente: só marcadores, nunca o texto da entrada.
    """

    agente: str
    executar: Callable[[], Awaitable[Any]]
    fila: asyncio.Semaphore | None = None
    log_extras: dict[str, Any] = field(default_factory=dict)


def coordenadas_do_catalogo(item: Any) -> dict[str, float]:
    """latitude/longitude do item do catálogo para o EventCandidate, só se vierem as duas."""
    latitude, longitude = getattr(item, "latitude", None), getattr(item, "longitude", None)
    if latitude is None or longitude is None:
        return {}
    return {"latitude": latitude, "longitude": longitude}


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
        espera = [0.0] * len(chamadas)

        async def com_timeout(i: int, chamada: Chamada):
            async def medir():
                inicio = time.perf_counter()
                try:
                    return await asyncio.wait_for(chamada.executar(), timeout=self.planner.agent_timeout_seconds)
                finally:
                    duracao[i] = time.perf_counter() - inicio

            if chamada.fila is None:
                return await medir()
            inicio_fila = time.perf_counter()
            async with chamada.fila:
                espera[i] = time.perf_counter() - inicio_fila
                return await medir()

        brutos = await asyncio.gather(*(com_timeout(i, c) for i, c in enumerate(chamadas)),
                                      return_exceptions=True)
        resultados, registros = [], []
        for i, (chamada, bruto) in enumerate(zip(chamadas, brutos)):
            ms = int(duracao[i] * 1000)
            fonte = self.fonte(chamada.agente)
            if isinstance(bruto, TimeoutError):
                detalhe = f"Sem resposta em {self.planner.agent_timeout_seconds:g}s."
                registro = AgentStatus(agente=chamada.agente, situacao="timeout", fonte=fonte,
                                       duracao_ms=ms, detalhe=detalhe)
                resultados.append(None)
            elif isinstance(bruto, BaseException):
                # Só o tipo do erro vai para a resposta e para o log: a mensagem pode trazer
                # texto da entrada (por exemplo, o endereço lido do cartaz) ou dados internos.
                registro = AgentStatus(agente=chamada.agente, situacao="falhou", fonte=fonte,
                                       duracao_ms=ms, detalhe=type(bruto).__name__)
                resultados.append(None)
            else:
                registro = AgentStatus(agente=chamada.agente, situacao="ok", fonte=fonte, duracao_ms=ms)
                resultados.append(bruto)
            registros.append(registro)
            extras = dict(chamada.log_extras)
            if isinstance(bruto, TransportEstimate) and bruto.destino_origem is not None:
                extras["destino_por_coordenadas"] = bruto.destino_origem == "coordenadas"
                extras["destino_origem"] = bruto.destino_origem
            if registro.situacao == "falhou":
                extras["erro_tipo"] = registro.detalhe
            registrar("planner_agente", agente=registro.agente, fonte=registro.fonte, situacao=registro.situacao,
                      duracao_ms=round(duracao[i] * 1000, 2), fila_ms=round(espera[i] * 1000, 2), **extras)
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
                ranking: list[str] | None = None,
                clima: WeatherForecast | None = None,
                ambiente: Literal["aberto", "coberto"] | None = None) -> Chamada:
        filtros = filtros_eventos(pedido, execution_id=execution_id, exclude_codigos=exclude_codigos,
                                 ambiente=ambiente, restricoes=restricoes)
        return Chamada("eventos", lambda: self._escolher(
            "eventos", lambda f: self._eventos_real(f, ranking or [], clima),
            lambda f: mocks.eventos(f, ranking=ranking, previsao=clima))(filtros))

    def clima(self, pedido: PlanRequest, regiao: str | None = None) -> Chamada:
        pedido_clima = pedido.model_copy(update={"regiao": regiao}) if regiao else pedido
        return Chamada("clima", lambda: self._escolher("clima", self._clima_real, mocks.clima)(pedido_clima))

    def transporte(self, pedido: PlanRequest, candidato: EventCandidate) -> Chamada:
        fila = None if self.fonte("transporte") == "mock" else self._transport_lock
        executar = self._escolher("transporte", self._transporte_real, mocks.transporte)
        # O log diz se a rota foi calculada pelas coordenadas, sem o endereço nem as coordenadas.
        # Só o adaptador real repassa coord_destino; o mock e os substitutos calculam pela RA.
        _, coordenadas = self.destino_transporte(candidato)
        por_coordenadas = coordenadas is not None and executar == self._transporte_real
        return Chamada("transporte", lambda: executar(pedido, candidato), fila,
                       log_extras={"destino_por_coordenadas": por_coordenadas})

    @staticmethod
    def destino_transporte(candidato: EventCandidate) -> DestinoTransporte:
        # Sem coordenadas, a RA é mais fácil de localizar no Nominatim que o endereço do catálogo.
        regiao = candidato.regiao_administrativa
        destino = regiao if regiao and regiao != "Não informada" else (candidato.endereco or regiao)
        coordenadas = None
        if candidato.latitude is not None and candidato.longitude is not None:
            coordenadas = (candidato.latitude, candidato.longitude)
        return destino, coordenadas

    def financeiro(self, proposta: FinancialRequest) -> Chamada:
        return Chamada("financeiro", lambda: self._escolher(
            "financeiro", self._financeiro_real, mocks.financeiro)(proposta))

    # ------------------------------------------------------------ adaptadores reais

    async def _rag_real(self, pedido: PlanRequest) -> list[str]:
        from ...retrieval import search

        if self.settings.catalog_source == "demo":
            return []  # Eventos usa a consulta textual sobre o catálogo local.
        resultado = await search(SearchRequest(message=pedido.mensagem, requested_dates=[pedido.data]),
                                 self.settings, self._client())
        return [match.codigo for match in resultado.matches]

    async def _eventos_real(self, filtros: EventsFilter, ranking: list[str], clima: WeatherForecast | None) -> EventsResponse:
        from ..events import EventsAgent

        resposta = await EventsAgent(self.settings).discover(
            filtros, self._client(), ranking_codigos=ranking, previsao=clima)
        if resposta.status == "error":
            raise RuntimeError("; ".join(resposta.mensagens_aviso) or "Agente de Eventos retornou erro.")
        return resposta

    async def _clima_real(self, pedido: PlanRequest) -> WeatherForecast:
        from ..weather import get_route_weather_forecast

        destino = regiao_destino(pedido) or pedido.origem
        return await get_route_weather_forecast(
            origem=pedido.origem,
            destino=destino,
            data_consulta=pedido.data,
            client=self._client(),
            meio_transporte=pedido.meio_transporte,
            periodo=periodo_pedido(pedido.mensagem),
        )

    async def _transporte_real(self, pedido: PlanRequest, candidato: EventCandidate) -> TransportEstimate:
        # Import tardio mantém a avaliação financeira independente de requests.
        from ..transport import calcular_transporte

        destino, coordenadas = self.destino_transporte(candidato)
        argumentos = {"coord_destino": coordenadas} if coordenadas is not None else {}
        if pedido.coordenadas_origem is not None:
            argumentos["coord_origem"] = pedido.coordenadas_origem
        resposta = await asyncio.to_thread(
            calcular_transporte, pedido.meio_transporte, pedido.participantes,
            pedido.origem, destino, pedido.data.isoformat(), **argumentos,
        )
        if "erro" in resposta:
            raise RuntimeError(resposta["erro"])
        ida_e_volta = TransportLeg(
            sentido="ida_e_volta", valor_centavos=resposta.get("custo_total_centavos"),
            incidencia="grupo", tipo_valor="estimado",
            fonte="Agente de Transporte: estimativa de ida e volta para o grupo, incluindo os veículos necessários.",
            observacao=resposta.get("aviso"),
        )
        return TransportEstimate(
            meio=resposta["meio"], distancia_km=resposta.get("distancia_ida_km"),
            tempo_estimado_min=resposta.get("tempo_estimado_min"),
            destino_origem=resposta.get("destino_origem"),
            trechos=[ida_e_volta],
        )

    async def _financeiro_real(self, proposta: FinancialRequest) -> FinancialResponse:
        from ..financial import FinancialAgent

        return await asyncio.to_thread(FinancialAgent().evaluate, proposta)

    def _client(self) -> httpx.AsyncClient:
        if self.client is None:
            raise RuntimeError("Agentes reais precisam de um httpx.AsyncClient.")
        return self.client
