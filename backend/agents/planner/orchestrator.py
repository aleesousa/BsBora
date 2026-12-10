"""Fluxo do Agente Planejador.

Fase 1 (planejar): Eventos seleciona candidatos do catálogo com apoio do RAG e
do clima. O transporte e o orçamento são calculados para cada opção. O agente
Financeiro orienta a revisão e o Planejador apresenta até 3 opções aprovadas.

Fase 2 (detalhar): recupera a opção escolhida da sessão e monta o roteiro do dia,
com horários, custos, transporte e um plano B coberto para chuva.
"""

import asyncio
from datetime import date, datetime, time
import time as time_module
from typing import Literal
import uuid

import httpx

from ...config import Settings
from ...contracts import CinemaTour, EventTour, today_local
from ...errors import AssistantError
from ...events_adapter import load_events, load_reconciliation_catalog
from ...events_reconciler import DadosCartaz, StatusConciliacao, conciliar_evento_cartaz
from ...security import injection_rule, reject_injection
from ..contracts import EventCandidate, EventsResponse, FinancialResponse, PosterExtraction, WeatherForecast
from ..events import EventsAgent, clima_do_candidato, ordenar_candidatos
from ..poster_reader import read_poster
from ..weather import normalize_ra_name, resolve_ra
from .agents import (
    MARGEM_CHEGADA_MIN, AgentGateway, DestinoTransporte, aceita_coberto_com_chuva, avaliar_sessoes,
    coordenadas_do_catalogo,
    extrair_disponibilidade, filtros_eventos, orcamento_efetivo, periodo_pedido, regiao_destino,
)
from .config import PlannerSettings
from .eventos_llm import AnaliseEventos, EventosLLM, resumo_evento, selecao_deterministica
from .financial_proposals import (
    preco_entrada, proposta_financeira, roteiro_inclui_gasto_novo, versao_proposta,
)
from .financeiro_llm import FinanceiroLLM, OrientacaoFinanceira
from .llm import LLMError, MARCOS_ROTEIRO, PlannerLLM, ProximoPassoLLM, RoteiroLLM, SugestoesLLM
from .mocks import CANDIDATOS_MOCK
from .observability import medir, registrar
from .roteiros import (
    BRASILIA, agenda_passeio, horario_plano_chuva, inicio_sessao, roteiro_deterministico, roteiro_sessao,
    validar_roteiro_passeio,
)
from .schemas import (
    AgentStatus, DetailRequest, FinancialAssessment, Itinerary, ItineraryStep, JustificationRequest,
    JustificationResponse, PlanRequest, PlanResponse, RainPlan, SessionState, Suggestion, TransportEstimate,
)
from .sessions import SessionStore, store

NOMES = {"rag": "RAG", "eventos": "Eventos", "clima": "Clima", "transporte": "Transporte", "financeiro": "Financeiro"}
MOTIVO_DETERMINISTICO = "Atende aos filtros e cabe no orçamento."
ChaveTransporte = tuple[str | None, DestinoTransporte, date, str, int]


FONTES_DEGRADADAS = frozenset({"falhou", "arquivo_local_apos_falha"})
AVISO_CATALOGO_INDISPONIVEL = ("Não consegui consultar o catálogo agora; a análise usa só os dados do cartaz. "
                               "Confira preço e horário na fonte do evento.")
AVISO_CATALOGO_PARCIAL = ("Parte do catálogo não respondeu; a conferência do cartaz pode estar incompleta. "
                          "Confira preço e horário na fonte do evento.")


def _tem_previsao_de_chuva(candidato: EventCandidate, dia: date,
                          clima_por_regiao: dict[str, WeatherForecast]) -> bool:
    previsao = clima_do_candidato(candidato, None, clima_por_regiao)
    if previsao is None or not previsao.chove or previsao.status != "disponivel" or previsao.data != dia:
        return False
    regiao, _, _, destino_aproximado = resolve_ra(candidato.regiao_administrativa)
    regiao_prevista, _, _, previsao_aproximada = resolve_ra(previsao.regiao)
    return regiao == regiao_prevista and not (
        destino_aproximado or previsao_aproximada or previsao.localizacao_aproximada
    )


class Planner:
    # Origem do catálogo usado na última conciliação: completo, parcial, indisponivel ou exemplos.
    catalogo_origem: str | None = None

    def __init__(self, gateway: AgentGateway, llm: PlannerLLM, sessions: SessionStore, *,
                 exibir_avisos_clima: bool = True):
        self.gateway = gateway
        self.llm = llm
        self.sessions = sessions
        self.exibir_avisos_clima = exibir_avisos_clima
        self.eventos_llm = EventosLLM(llm.provedor, gateway.planner.events_model)
        self.financeiro_llm = FinanceiroLLM(llm.provedor, gateway.planner.financial_model)

    @classmethod
    def from_settings(cls, client: httpx.AsyncClient | None, settings: Settings | None,
                      planner_settings: PlannerSettings | None = None, *, sessions: SessionStore = store,
                      exibir_avisos_clima: bool = True) -> "Planner":
        planner_settings = planner_settings or PlannerSettings.from_env(
            default_agents_mode="real" if settings is not None else "mock")
        return cls(AgentGateway(planner_settings, client, settings),
                   PlannerLLM(planner_settings, client, settings), sessions, exibir_avisos_clima=exibir_avisos_clima)

    def _avisos_eventos(self, eventos: EventsResponse) -> list[str]:
        if self.exibir_avisos_clima:
            return eventos.mensagens_aviso
        return [aviso for aviso in eventos.mensagens_aviso if aviso not in eventos.avisos_clima]

    # ================================================================ Fase 1

    async def planejar(self, pedido: PlanRequest, *, resposta_rapida: bool = False) -> PlanResponse:
        reject_injection(pedido.model_dump(mode="json", exclude={"imagem_cartaz_base64"}), source="request")
        if pedido.catalog_source is not None:
            self.gateway.settings.check_catalog(pedido.catalog_source, pedido.catalog_tables or [pedido.catalog_table])
        session_id = pedido.session_id or self.sessions.new_id()
        execution_id = uuid.uuid4().hex

        if pedido.cartaz is not None or pedido.imagem_cartaz_base64 is not None:
            return await self._planejar_cartaz(pedido, session_id, execution_id)

        ocupados = set(pedido.periodos_ocupados)
        periodo = filtros_eventos(pedido).periodo if ocupados else None
        if len(ocupados) == 3 or periodo in ocupados:
            dia = pedido.data.strftime("%d/%m/%Y")
            if len(ocupados) == 3:
                aviso = f"Todos os períodos de {dia} já estão ocupados em Meu mês. Escolha outra data."
            else:
                turno = "manhã" if periodo == "manha" else periodo
                aviso = f"A {turno} de {dia} já está ocupada em Meu mês. Escolha outro período ou outra data."
            return self._resposta_fase1(
                session_id, execution_id, pedido, sugestoes=[], dados={}, avaliacoes=[], clima=None,
                registros=[], avisos=[aviso], origem_llm="deterministico", revisoes=0,
                analises_eventos=[], orientacoes_financeiras=[],
            )

        if self.gateway.planner.llm_mode != "fake" and self.llm.provedor.settings.chat_provider == "deepseek":
            resposta_rapida = False
        self.llm.avisos.clear()
        registros: list[AgentStatus] = []
        avisos: list[str] = []
        if pedido.catalog_source == "demo":
            avisos.append("Este planejamento usa o catálogo fictício de demonstração.")
        analises_eventos: list[AnaliseEventos] = []
        orientacoes_financeiras: list[OrientacaoFinanceira] = []
        clima_por_regiao: dict[str, WeatherForecast] = {}
        regioes_consultadas: set[str] = set()
        ambiente = None

        (ranking,), r = await self.gateway.em_paralelo([self.gateway.rag(pedido)])
        registros += r
        (eventos,), r = await self.gateway.em_paralelo([
            self.gateway.eventos(pedido, execution_id=execution_id, ranking=ranking)])
        registros += r
        if eventos is not None:
            avisos += self._avisos_eventos(eventos)

        unicos = {c.codigo: c for c in eventos.candidatos} if eventos else {}
        clima = await self._atualizar_clima_destinos(
            pedido, list(unicos.values()), clima_por_regiao, regioes_consultadas, registros, avisos,
        )

        if unicos and aceita_coberto_com_chuva(pedido) and all(
            _tem_previsao_de_chuva(c, pedido.data, clima_por_regiao) for c in unicos.values()
        ):
            ambiente = "coberto"
            if self.exibir_avisos_clima:
                avisos.append("Com chuva prevista nos destinos, buscamos os locais cobertos que você aceitou como alternativa.")
            (eventos,), r = await self.gateway.em_paralelo([
                self.gateway.eventos(pedido, execution_id=execution_id, ranking=ranking, ambiente=ambiente)])
            registros += r
            if eventos is not None:
                avisos += self._avisos_eventos(eventos)
            unicos = {c.codigo: c for c in eventos.candidatos} if eventos else {}
            clima = await self._atualizar_clima_destinos(
                pedido, list(unicos.values()), clima_por_regiao, regioes_consultadas, registros, avisos,
                clima_atual=clima,
            )

        candidatos = await self._selecionar_eventos(
            pedido, list(unicos.values()), ranking, clima, analises_eventos, avisos,
            tentativa=0, clima_por_regiao=clima_por_regiao, usar_llm=not resposta_rapida,
        )
        if not candidatos:
            if analises_eventos:
                avisos.append("Eventos não selecionou opções relevantes entre os candidatos do catálogo.")
            elif eventos is None:
                avisos.append("Sem candidatos do Agente de Eventos: não foi possível sugerir passeios.")
            else:
                avisos.append("Nenhum passeio atendeu aos filtros do pedido.")

        dados = {}
        avaliacoes = []
        revisoes = 0
        cache_transporte: dict[ChaveTransporte, TransportEstimate] | None = {} if resposta_rapida else None
        while candidatos:
            novos_dados, r, novas_avaliacoes = await self._avaliar(
                pedido, candidatos, execution_id, revisoes, cache_transporte=cache_transporte,
            )
            dados.update(novos_dados)
            registros += r
            avaliacoes += novas_avaliacoes

            reprovados = {codigo: f for codigo, (_, _, f) in dados.items() if f and f.status == "revisao_necessaria"}
            total_aprovados = sum(f is not None and f.status == "aprovado" for _, _, f in dados.values())
            meta_da_busca = 1 if resposta_rapida else 3
            buscar_alternativa = bool(reprovados) and total_aprovados < meta_da_busca and revisoes < self.gateway.planner.max_revision_rounds
            registrar("planner_rodada", tentativa=revisoes, candidatos=len(candidatos), aprovados_acumulados=total_aprovados)
            orientacao = None
            if not resposta_rapida:
                orientacao = await self._orientar_financeiro(pedido, avaliacoes, revisoes, buscar_alternativa, avisos)
            if orientacao is not None:
                orientacoes_financeiras.append(orientacao)
            if not buscar_alternativa:
                break

            referencia = orientacao.codigo if orientacao else next(iter(reprovados))
            restricoes = reprovados[referencia].restricoes_nova_proposta
            revisoes += 1
            avisos.append(f"Revisão financeira {revisoes}: manter {pedido.participantes} participantes e teto de "
                          f"{pedido.orcamento_centavos} centavos; buscar outra opção após a reprovação.")
            (alternativas,), r = await self.gateway.em_paralelo([self.gateway.eventos(
                pedido, execution_id=execution_id, exclude_codigos=list(dados), restricoes=restricoes,
                ranking=ranking, clima=clima, ambiente=ambiente)])
            registros += r
            if alternativas is None:
                break
            avisos += self._avisos_eventos(alternativas)
            novos = {c.codigo: c for c in alternativas.candidatos if c.codigo not in dados}
            clima = await self._atualizar_clima_destinos(
                pedido, list(novos.values()), clima_por_regiao, regioes_consultadas, registros, avisos,
                clima_atual=clima,
            )
            candidatos = await self._selecionar_eventos(
                pedido, list(novos.values()), ranking, clima, analises_eventos, avisos, tentativa=revisoes,
                revisao={"codigo_reprovado": referencia, "restricoes": restricoes.model_dump(mode="json"),
                         "prioridade": orientacao.prioridade if orientacao else "menor_custo_total"},
                clima_por_regiao=clima_por_regiao, usar_llm=not resposta_rapida,
            )
            if not candidatos:
                avisos.append("A busca de revisão não encontrou novos candidatos.")

        aprovados = {codigo: item for codigo, item in dados.items() if item[2] and item[2].status == "aprovado"}
        if aprovados and resposta_rapida:
            escolhidos = [(codigo, MOTIVO_DETERMINISTICO) for codigo in list(aprovados)[:3]]
            origem_llm = "deterministico"
        elif aprovados:
            escolhidos, origem_llm = await self._escolher(
                pedido, aprovados, clima, analises_eventos, orientacoes_financeiras)
        else:
            escolhidos = []
            orientacao, origem_llm = await self._orientar_sem_sugestoes(
                pedido, avaliacoes, registros, usar_llm=not resposta_rapida,
            )
            avisos.insert(0, orientacao)
        if ambiente == "coberto":
            escolhidos = [(codigo, dados[codigo][0].descricao or motivo) for codigo, motivo in escolhidos[:1]]
        if escolhidos:
            primeiro_candidato = dados[escolhidos[0][0]][0]
            clima = clima_do_candidato(primeiro_candidato, clima, clima_por_regiao) or clima
        por_codigo = {a.codigo: a for a in avaliacoes}
        sugestoes = [montar_sugestao(i + 1, *dados[codigo], motivo, por_codigo[codigo].versao_proposta)
                    for i, (codigo, motivo) in enumerate(escolhidos)]
        if avaliacoes and not sugestoes:
            avisos.append("Nenhuma opção recebeu aprovação financeira.")
        elif ambiente is None and 0 < len(sugestoes) < 3:
            avisos.append(f"Somente {len(sugestoes)} opção(ões) receberam aprovação financeira.")
        if revisoes == self.gateway.planner.max_revision_rounds and any(
                f and f.status == "revisao_necessaria" for _, _, f in dados.values()):
            avisos.append(f"Busca de alternativas encerrada no limite de {revisoes} revisão(ões).")
        avisos += self.llm.avisos + avisos_financeiros(avaliacoes)
        plano = self._resposta_fase1(session_id, execution_id, pedido, sugestoes, dados, avaliacoes,
                                      clima, registros, avisos, origem_llm, revisoes, analises_eventos,
                                      orientacoes_financeiras, clima_por_regiao=clima_por_regiao)
        plano.justificativas_pendentes = bool(sugestoes and resposta_rapida and self.gateway.planner.llm_mode != "fake")
        return plano

    async def _atualizar_clima_destinos(
        self,
        pedido: PlanRequest,
        candidatos: list[EventCandidate],
        clima_por_regiao: dict[str, WeatherForecast],
        consultadas: set[str],
        registros: list[AgentStatus],
        avisos: list[str],
        *,
        clima_atual: WeatherForecast | None = None,
    ) -> WeatherForecast | None:
        """Consulta o clima agrupando as RAs de destino dos candidatos sem repetir chamadas."""
        novas_regioes: list[tuple[str, str]] = []
        for c in candidatos:
            ra = (c.regiao_administrativa or "").strip()
            if not ra or ra == "Não informada":
                continue
            chave, nome_exibicao, _, fb = resolve_ra(ra)
            grupo = chave if not fb else f"fallback:{normalize_ra_name(ra) or 'df'}"
            if grupo not in consultadas:
                consultadas.add(grupo)
                novas_regioes.append((grupo, nome_exibicao if not fb else ra))

        if not novas_regioes and not consultadas:
            alvo = regiao_destino(pedido) or pedido.origem
            chave, nome_exibicao, _, fb = resolve_ra(alvo)
            grupo = chave if not fb else f"fallback:{normalize_ra_name(alvo) or 'df'}"
            consultadas.add(grupo)
            novas_regioes.append((grupo, nome_exibicao if not fb else alvo))

        if novas_regioes:
            previsoes, r = await self.gateway.em_paralelo(
                [self.gateway.clima(pedido, regiao=ra_nome) for _, ra_nome in novas_regioes]
            )
            registros += r
            for (grupo, _), prev in zip(novas_regioes, previsoes):
                if prev is not None:
                    clima_por_regiao[grupo] = prev
                    chave_prev, _, _, fb_prev = resolve_ra(prev.regiao)
                    if not fb_prev:
                        clima_por_regiao[chave_prev] = prev
                    if self.exibir_avisos_clima and prev.aviso:
                        avisos.append(prev.aviso)

        if candidatos:
            for c in candidatos:
                prev_cand = clima_do_candidato(c, None, clima_por_regiao)
                if prev_cand is not None:
                    return prev_cand
        if clima_atual is not None:
            return clima_atual
        return next(iter(clima_por_regiao.values()), None)

    async def _selecionar_eventos(self, pedido, candidatos, ranking, clima, analises, avisos, *,
                                  tentativa, revisao=None, clima_por_regiao=None, usar_llm=True):
        ordenados = ordenar_candidatos(
            candidatos, ranking, clima, pedido.mensagem, clima_por_regiao=clima_por_regiao
        )
        clima_contexto = (
            clima_do_candidato(ordenados[0], clima, clima_por_regiao) if ordenados else clima
        )
        limite = self.gateway.planner.max_candidates
        por_codigo = {c.codigo: c for c in ordenados}
        usa_llm = usar_llm and self.gateway.planner.llm_mode != "fake" and bool(ordenados)
        if usa_llm:
            reject_injection([c.model_dump(mode="json") for c in ordenados], source="catalog")
            try:
                analise = await self.eventos_llm.selecionar(
                    pedido, ordenados, clima_contexto, tentativa, limite, revisao
                )
            except LLMError as exc:
                avisos.append(f"{exc} Eventos selecionou candidatos por regra fixa.")
            else:
                analises.append(analise)
                return [por_codigo[s.codigo] for s in analise.selecao]
        selecionados = selecao_deterministica(
            ordenados, pedido, clima_contexto, limite, revisao, clima_por_regiao=clima_por_regiao
        )
        candidatos_fallback = [por_codigo[s.codigo] for s in selecionados]
        if not usa_llm:
            reject_injection([c.model_dump(mode="json") for c in candidatos_fallback], source="catalog")
        return candidatos_fallback

    async def _orientar_financeiro(self, pedido, avaliacoes, tentativa, buscar_alternativa, avisos):
        if self.gateway.planner.llm_mode != "fake":
            try:
                return await self.financeiro_llm.orientar(pedido, avaliacoes, tentativa, buscar_alternativa)
            except LLMError as exc:
                avisos.append(f"{exc} Financeiro manteve os cálculos e a orientação por regra fixa.")
        return None

    async def _estimar_transportes(self, pedido, candidatos, cache: dict[ChaveTransporte, TransportEstimate]):
        por_chave = {}
        chaves = []
        for candidato in candidatos:
            chave = (pedido.origem, self.gateway.destino_transporte(candidato), pedido.data,
                     pedido.meio_transporte, pedido.participantes)
            chaves.append(chave)
            if chave not in cache:
                por_chave.setdefault(chave, candidato)
        resultados, registros = await self.gateway.em_paralelo(
            [self.gateway.transporte(pedido, c) for c in por_chave.values()]
        )
        cache.update((chave, valor) for chave, valor in zip(por_chave, resultados) if valor is not None)
        registrar("planner_transporte_reuso", candidatos=len(chaves), consultas=len(por_chave),
                  reutilizadas=len(chaves) - len(por_chave))
        return [cache.get(chave) for chave in chaves], registros

    async def _avaliar(self, pedido, candidatos, execution_id, tentativa, *, transportes=None,
                       ingresso_do_cartaz=False, cache_transporte=None):
        """Avalia a proposta completa, reutilizando o transporte quando já estimado."""
        r = []
        if transportes is None:
            if cache_transporte is not None:
                transportes, r = await self._estimar_transportes(pedido, candidatos, cache_transporte)
            else:
                transportes, r = await self.gateway.em_paralelo(
                    [self.gateway.transporte(pedido, c) for c in candidatos])
        propostas = [proposta_financeira(pedido, c, t, ingresso_do_cartaz=ingresso_do_cartaz)
                     for c, t in zip(candidatos, transportes)]
        financeiros, rf = await self.gateway.em_paralelo([self.gateway.financeiro(p) for p in propostas])
        avaliacoes = [FinancialAssessment(
            execution_id=execution_id, codigo=c.codigo, tentativa=tentativa, proposta=p,
            versao_proposta=versao_proposta(pedido, c, t, p), resultado=f,
        ) for c, t, p, f in zip(candidatos, transportes, propostas, financeiros)]
        dados = {c.codigo: (c, t, f) for c, t, f in zip(candidatos, transportes, financeiros)}
        return dados, r + rf, avaliacoes

    async def _orientar_sem_sugestoes(self, pedido: PlanRequest, avaliacoes: list[FinancialAssessment],
                                      registros: list[AgentStatus], *, usar_llm: bool = True) -> tuple[str, str]:
        acoes = {}
        if any(r.situacao != "ok" and r.agente in ("eventos", "transporte", "financeiro") for r in registros):
            acoes["tentar_novamente"] = "Tente a busca novamente para atualizar os dados indisponíveis."
        if not avaliacoes and "tentar_novamente" not in acoes:
            acoes["alterar_data"] = "Consulte outra data para o passeio."
            acoes["rever_filtros"] = "Revise os filtros do pedido para ampliar a busca."
        if any(a.resultado and a.resultado.status == "dados_insuficientes" for a in avaliacoes):
            acoes["completar_custos"] = "Confira os dados que faltam nas avaliações de custo antes de refazer o plano."
        if any(a.resultado and a.resultado.status == "revisao_necessaria" for a in avaliacoes):
            acoes["buscar_menor_custo"] = "Peça um passeio de menor custo para manter o orçamento do grupo."
        if not acoes:
            acoes["tentar_novamente"] = "Repita a consulta para obter a avaliação financeira."
        if not usar_llm:
            return next(iter(acoes.values())), "deterministico"
        try:
            resposta, origem = await self.llm.gerar("orientar_sem_sugestoes", {
                "pedido": pedido.mensagem, "acoes_disponiveis": acoes,
            }, ProximoPassoLLM)
            if resposta.acao not in acoes:
                raise LLMError("O Planejador indicou uma ação incompatível com o resultado da busca.")
            return acoes[resposta.acao], origem
        except LLMError as exc:
            self.llm.avisos.append(f"{exc} O próximo passo foi definido por regra fixa.")
            return next(iter(acoes.values())), "deterministico"

    async def _escolher(self, pedido, dados, clima, analises_eventos, orientacoes) -> tuple[list[tuple[str, str]], str]:
        """A LLM só recebe e pode escolher candidatos financeiramente aprovados."""
        evidencias = {s.codigo: s.model_dump(mode="json") for a in analises_eventos for s in a.selecao
                      if s.codigo in dados}
        resumo = {
            "pedido": pedido.model_dump(mode="json", exclude={"session_id"}),
            "clima": clima.model_dump(mode="json") if clima else None,
            "candidatos": [resumo_candidato(c, t, f) for c, t, f in dados.values()],
            "evidencias_eventos": evidencias,
            "prioridade_financeira": next((o.codigo for o in reversed(orientacoes)
                                           if o.prioridade == "priorizar_aprovada" and o.codigo in dados), None),
        }
        escolhidos: list[tuple[str, str]] = []
        origem = "deterministico"
        try:
            resposta, origem = await self.llm.gerar("sugestoes", resumo, SugestoesLLM)
            if injection_rule(resposta.model_dump(mode="json")):
                raise LLMError("Resposta da LLM bloqueada pela verificação de segurança.")
            for item in resposta.sugestoes:
                # Só aceita códigos que vieram dos agentes, sem repetição.
                if item.codigo in dados and item.codigo not in {c for c, _ in escolhidos}:
                    escolhidos.append((item.codigo, item.motivo))
            if not escolhidos:
                raise LLMError("O Planejador não selecionou um código aprovado.")
        except LLMError as exc:
            self.llm.avisos.append(f"{exc} As sugestões foram escolhidas por regra fixa.")
            origem = "deterministico"

        # Completa apenas com aprovações, sem preencher vagas com pendências/reprovações.
        for codigo in dados:
            if len(escolhidos) == 3:
                break
            if codigo not in {c for c, _ in escolhidos}:
                escolhidos.append((codigo, "Escolhido por regra: combina com os filtros e com o orçamento."))
        return escolhidos[:3], origem

    async def justificar(self, pedido: JustificationRequest) -> JustificationResponse:
        estado = self.sessions.get(pedido.session_id)
        if estado is None or estado.execution_id != pedido.execution_id:
            raise AssistantError(404, "Planejamento não encontrado ou expirado.")
        resposta = JustificationResponse(execution_id=pedido.execution_id, motivos={})
        codigos = {s.codigo for s in estado.sugestoes if s.status_financeiro == "aprovado"}
        if not codigos or self.gateway.planner.llm_mode == "fake" or estado.pedido.cartaz is not None:
            return resposta
        candidatos = [resumo_evento(c) for c in estado.candidatos if c.codigo in codigos]
        try:
            with medir("planner_geracao", agente="planejador", tarefa="justificar"):
                textos = await self.llm.provedor.consultar(
                    "Explique em português, em uma frase por passeio, por que combina com o pedido. "
                    "Use os códigos e as informações do catálogo fornecidos. Omita preços e horários.",
                    {"pedido": estado.pedido.mensagem, "candidatos": candidatos}, SugestoesLLM,
                    agente="planejador", tarefa="justificar", num_predict=360,
                )
                if injection_rule(textos.model_dump(mode="json")):
                    raise LLMError("Justificativas bloqueadas pela verificação de segurança.")
        except LLMError:
            return resposta
        for item in textos.sugestoes:
            if item.codigo in codigos and item.motivo.strip():
                resposta.motivos.setdefault(item.codigo, item.motivo.strip())
        return resposta

    def _resposta_fase1(self, session_id, execution_id, pedido, sugestoes, dados, avaliacoes, clima,
                        registros, avisos, origem_llm, revisoes, analises_eventos, orientacoes_financeiras, *,
                        clima_por_regiao: dict[str, WeatherForecast] | None = None,
                        conciliacao_cartaz=None) -> PlanResponse:
        avisos = avisos_unicos(avisos + avisos_de_falha(registros))
        # A conciliação fica na sessão para /detalhar bloquear planos com divergência.
        self.sessions.save(session_id, SessionState(
            pedido=pedido, sugestoes=sugestoes, candidatos=[c for c, _, _ in dados.values()],
            financeiro={codigo: f for codigo, (_, _, f) in dados.items() if f is not None}, clima=clima,
            clima_por_regiao=clima_por_regiao or {},
            execution_id=execution_id, transportes={codigo: t for codigo, (_, t, _) in dados.items()},
            avaliacoes_financeiras=avaliacoes, avisos=avisos, conciliacao_cartaz=conciliacao_cartaz))
        return PlanResponse(session_id=session_id, sugestoes=sugestoes, clima=clima, agentes=registros,
                            avisos=avisos, llm=origem_llm, execution_id=execution_id,
                            avaliacoes_financeiras=avaliacoes, revisoes_realizadas=revisoes,
                            analises_eventos=analises_eventos, orientacoes_financeiras=orientacoes_financeiras,
                            modelo_planejador=self.llm.provedor.selecionar_modelo() if origem_llm in {"ollama", "deepseek"} else None,
                            conciliacao_cartaz=conciliacao_cartaz)

    async def planejar_com_cartaz(self, pedido, cartaz) -> PlanResponse:
        """Fase 1 a partir da imagem de um cartaz (Semana 5); ver planejamento_cartaz.py."""
        from .planejamento_cartaz import planejar_com_cartaz  # o módulo importa este arquivo

        return await planejar_com_cartaz(self, pedido, cartaz)

    async def _catalogo_conciliacao(self, dia) -> list:
        """Catálogo unificado (eventos, cinemas e passeios) usado na conciliação do cartaz.

        Compartilhado pelas rotas /planejar (JSON) e /planejar-com-cartaz (multipart).
        Falhas de carga não interrompem o planejamento: sem catálogo, o cartaz é avaliado sozinho.
        A origem fica em `self.catalogo_origem` e no evento `planner_catalogo` do log, junto
        com a fonte de cada parte (eventos, cinema e passeios) informada pelos carregadores.
        """
        falhas: list[str] = []
        # Preenchido pelos carregadores: supabase, arquivo_local, arquivo_local_apos_falha, falhou...
        fontes: dict[str, str] = {}
        eventos_base: list[EventTour] = []
        try:
            eventos_base = await load_events(self.gateway.settings, client=self.gateway.client, fontes=fontes)
        except Exception as erro:
            # Só o tipo do erro: a mensagem pode conter a URL ou a chave do Supabase.
            falhas.append(f"eventos:{type(erro).__name__}")
            eventos_base = []

        try:
            catalogo = await load_reconciliation_catalog(
                self.gateway.settings,
                client=self.gateway.client,
                events=eventos_base,
                fontes=fontes,
            )
        except Exception as erro:
            falhas.append(f"catalogo:{type(erro).__name__}")
            catalogo = list(eventos_base)

        # Os carregadores têm fallback próprio para arquivos locais: uma parte que caiu no
        # arquivo depois de uma falha do Supabase também conta como catálogo degradado.
        degradado = bool(falhas) or any(f in FONTES_DEGRADADAS for f in fontes.values())
        origem = ("parcial" if catalogo else "indisponivel") if degradado else "completo"
        # Lugares fictícios só no modo de teste: no modo real, um cartaz nunca é
        # conciliado com eventos inventados.
        if not catalogo and self.gateway.fonte("eventos") == "mock" and CANDIDATOS_MOCK:
            origem = "exemplos"
            catalogo = [
                EventTour(
                    codigo=c.codigo,
                    nome=c.nome,
                    descricao=c.descricao,
                    categoria=c.categoria,
                    regiao_administrativa=c.regiao_administrativa,
                    endereco=c.endereco,
                    preco_minimo=c.preco_minimo,
                    preco_maximo=c.preco_maximo,
                    hora_inicio=c.sessao_horario or time(19, 0),
                    data_inicio=dia,
                    data_fim=dia,
                    fonte_url=c.fonte_url,
                    verificado_em=c.verificado_em,
                    publicado=True,
                )
                for c in CANDIDATOS_MOCK
            ]
        self.catalogo_origem = origem
        registrar("planner_catalogo", origem=origem, itens=len(catalogo), fontes=fontes, falhas=falhas)
        return catalogo

    def avisos_do_catalogo(self) -> list[str]:
        """Aviso para a pessoa quando a conciliação não pôde usar o catálogo completo."""
        if self.catalogo_origem == "indisponivel":
            return [AVISO_CATALOGO_INDISPONIVEL]
        if self.catalogo_origem == "parcial":
            return [AVISO_CATALOGO_PARCIAL]
        return []

    def registro_conciliacao(self, conciliacao, inicio: float) -> AgentStatus:
        """Registra a conciliação na resposta (agentes) e no log (planner_agente)."""
        duracao_ms = (time_module.perf_counter() - inicio) * 1000
        fonte = self.gateway.fonte("eventos")
        detalhe = f"Conciliação multimodal: {conciliacao.status.value}"
        if self.catalogo_origem in ("indisponivel", "parcial", "exemplos"):
            detalhe += f" (catálogo: {self.catalogo_origem})"
        registrar("planner_agente", agente="eventos", tarefa="conciliacao", fonte=fonte, situacao="ok",
                  duracao_ms=round(duracao_ms, 2), resultado=conciliacao.status.value,
                  catalogo=self.catalogo_origem)
        return AgentStatus(agente="eventos", situacao="ok", fonte=fonte, duracao_ms=int(duracao_ms), detalhe=detalhe)

    async def _planejar_cartaz(self, pedido: PlanRequest, session_id: str, execution_id: str) -> PlanResponse:
        """Planeja com apoio de imagem/print (OCR) cruzado com catálogo (Semana 5)."""
        self.llm.avisos.clear()
        registros: list[AgentStatus] = []
        avisos: list[str] = []
        extracao_ocr: PosterExtraction | None = None
        cartaz_dados = pedido.cartaz
        disponibilidade = extrair_disponibilidade(pedido.mensagem)

        # 0. Se a imagem do cartaz foi enviada em Base64, acionar o leitor OCR automaticamente
        if pedido.imagem_cartaz_base64 is not None:
            with medir("planner_cartaz", rota="base64") as info:
                extracao_ocr = await asyncio.to_thread(read_poster, pedido.imagem_cartaz_base64)
                # Só o resultado da leitura e os NOMES dos campos legíveis; nunca o texto lido.
                info.update(fonte="ocr", ocr_status=extracao_ocr.status,
                            campos_legiveis=sorted(extracao_ocr.campos_legiveis),
                            confianca_media=extracao_ocr.confianca_media)
            avisos.extend(extracao_ocr.avisos)
            if extracao_ocr.status in ("arquivo_invalido", "ilegivel"):
                return PlanResponse(
                    session_id=session_id,
                    sugestoes=[],
                    clima=None,
                    agentes=registros,
                    avisos=avisos_unicos(avisos),
                    llm="deterministico",
                    execution_id=execution_id,
                    extracao_cartaz=extracao_ocr,
                )
            if cartaz_dados is None:
                cartaz_dados = DadosCartaz.model_validate(extracao_ocr.to_dados_cartaz())
        pedido = pedido.model_copy(update={"cartaz": cartaz_dados, "imagem_cartaz_base64": None,
                                           "orcamento_centavos": orcamento_efetivo(pedido)})

        # 1. Carregar catálogo unificado (eventos, cinemas e passeios) para conciliação com resiliência
        inicio_conciliacao = time_module.perf_counter()
        catalogo = await self._catalogo_conciliacao(pedido.data)

        # 2. Executar conciliação do cartaz com o catálogo
        resultado_cartaz = conciliar_evento_cartaz(pedido.cartaz, catalogo=catalogo)
        registros.append(self.registro_conciliacao(resultado_cartaz, inicio_conciliacao))
        avisos.extend(self.avisos_do_catalogo())

        if resultado_cartaz.mensagem_status:
            avisos.append(resultado_cartaz.mensagem_status)

        # 3. Caso Preço Desconhecido / Cortado (Semana 5 Aceite)
        if resultado_cartaz.status == StatusConciliacao.PRECO_DESCONHECIDO or resultado_cartaz.preco_estimado is None:
            aviso_preco = (
                "Preço do ingresso indisponível ou ilegível no cartaz e não localizado no catálogo. "
                "Por favor, confirme o valor do ingresso ou envie uma imagem mais legível antes de apresentar o total."
            )
            if aviso_preco not in avisos:
                avisos.append(aviso_preco)
            return PlanResponse(
                session_id=session_id,
                sugestoes=[],
                clima=None,
                agentes=registros,
                avisos=avisos_unicos(avisos),
                llm="deterministico",
                execution_id=execution_id,
                conciliacao_cartaz=resultado_cartaz,
                extracao_cartaz=extracao_ocr,
            )

        # 4. Seleção da Sessão com base na disponibilidade do usuário (incluindo proteção para horário cortado)
        sessoes = resultado_cartaz.sessoes_disponiveis
        if not sessoes:
            if disponibilidade.sair_apos is not None or disponibilidade.voltar_ate is not None:
                avisos.append(
                    "Os horários das sessões estão cortados, ilegíveis ou ausentes no cartaz e não foram localizados no catálogo. "
                    "Envie uma imagem mais nítida ou confirme o horário para verificar se a sessão é compatível com sua disponibilidade."
                )
                return PlanResponse(
                    session_id=session_id,
                    sugestoes=[],
                    clima=None,
                    agentes=registros,
                    avisos=avisos_unicos(avisos),
                    llm="deterministico",
                    execution_id=execution_id,
                    conciliacao_cartaz=resultado_cartaz,
                    extracao_cartaz=extracao_ocr,
                )
            avisos.append(
                "Horários das sessões ausentes ou cortados no cartaz e não informados no catálogo. "
                "Confirme o horário antes de concluir o planejamento."
            )
        # 5. Montagem do EventCandidate representativo do cartaz
        ev_cat = resultado_cartaz.evento_catalogo
        local_catalogo = ev_cat if "local" not in resultado_cartaz.campos_para_confirmar else None
        ingresso_do_cartaz = resultado_cartaz.origem_preco in {"cartaz", "divergente"}
        preco_cents = int(round(resultado_cartaz.preco_estimado * 100))
        nome_evento = ev_cat.nome if ev_cat else pedido.cartaz.nome_evento

        regiao = "Não informada"
        if local_catalogo and local_catalogo.regiao_administrativa and local_catalogo.regiao_administrativa != "Não informada":
            regiao = local_catalogo.regiao_administrativa
        elif pedido.cartaz.local and pedido.cartaz.local.strip():
            _, regiao_resolvida, _, _ = resolve_ra(pedido.cartaz.local)
            regiao = regiao_resolvida or pedido.cartaz.local

        endereco = (
            getattr(local_catalogo, "endereco", None)
            or getattr(local_catalogo, "local_nome", None)
            or getattr(local_catalogo, "cinema_nome", None)
        ) or pedido.cartaz.local or (regiao if regiao != "Não informada" else None)

        fonte_url = (
            getattr(ev_cat, "url_evento", None) or getattr(ev_cat, "fonte_url", None)
            if ev_cat
            else None
        ) or "cartaz:enviado"

        id_cat = getattr(ev_cat, "codigo", None) or getattr(ev_cat, "id_evento", None) if ev_cat else None
        codigo = f"cartaz-{id_cat}" if id_cat else f"cartaz-{uuid.uuid4().hex[:8]}"

        candidato = EventCandidate(
            codigo=codigo,
            nome=nome_evento,
            descricao=f"Evento extraído de cartaz: {nome_evento}.",
            categoria=getattr(ev_cat, "categoria", "cultura") if ev_cat else "cultura",
            regiao_administrativa=regiao,
            endereco=endereco,
            **coordenadas_do_catalogo(local_catalogo),
            cinema_nome=ev_cat.cinema_nome if isinstance(ev_cat, CinemaTour) else None,
            preco_minimo=resultado_cartaz.preco_estimado,
            preco_maximo=resultado_cartaz.preco_estimado,
            preco_minimo_centavos=preco_cents,
            preco_maximo_centavos=preco_cents,
            preco_aplicavel_centavos=preco_cents,
            preco_aplicavel_confirmado=not ingresso_do_cartaz,
            ambiente="coberto",
            duracao_estimada_minutos=getattr(ev_cat, "duracao_estimada_minutos", None) or 120,
            fonte_url=fonte_url,
            verificado_em=today_local(),
            tipo="cinema" if isinstance(ev_cat, CinemaTour) else "evento",
            sessao_data=pedido.data,
        )

        # 6. Verificar a chegada antes de avaliar o custo total.
        origem_informada = bool(pedido.origem and pedido.origem.strip())
        # As coordenadas do evento conciliado bastam como destino, mesmo sem RA nem local no cartaz.
        destino_informado = bool((ev_cat and regiao != "Não informada") or (pedido.cartaz.local and pedido.cartaz.local.strip())
                                 or AgentGateway.destino_transporte(candidato)[1] is not None)
        transporte = None
        if origem_informada and destino_informado:
            (transporte,), r = await self.gateway.em_paralelo([self.gateway.transporte(pedido, candidato)])
            registros += r
        tempo = transporte.tempo_estimado_min if transporte else None
        sessao_escolhida, sessoes_avaliadas = avaliar_sessoes(sessoes, disponibilidade, tempo, pedido.data)
        if sessoes and origem_informada and destino_informado:
            if sessao_escolhida is None:
                avisos.append("Nenhuma sessão do cartaz é compatível com a disponibilidade informada.")
                avisos.extend(f"Sessão das {s.horario:%H:%M}. {s.motivo}" for s in sessoes_avaliadas)
            elif disponibilidade.sair_apos is not None and tempo is None:
                avisos.append("Não foi possível estimar o tempo de deslocamento. Tente novamente para verificar a chegada à sessão.")
            if sessao_escolhida is None or (disponibilidade.sair_apos is not None and tempo is None):
                return PlanResponse(
                    session_id=session_id, sugestoes=[], agentes=registros,
                    avisos=avisos_unicos(avisos + avisos_de_falha(registros)), llm="deterministico",
                    execution_id=execution_id, conciliacao_cartaz=resultado_cartaz, extracao_cartaz=extracao_ocr,
                )
        candidato = candidato.model_copy(update={
            "sessao_horario": sessao_escolhida,
            "horarios": sessao_escolhida.strftime("%H:%M") if sessao_escolhida else None,
        })

        if not origem_informada or not destino_informado:
            proposta_sem_transporte = proposta_financeira(pedido, candidato, None, ingresso_do_cartaz=ingresso_do_cartaz)
            (financeiro,), rf = await self.gateway.em_paralelo([self.gateway.financeiro(proposta_sem_transporte)])
            registros += rf
            saldo_pos_ingresso_cents = pedido.orcamento_centavos - (preco_cents * pedido.participantes)
            saldo_pos_ingresso_reais = saldo_pos_ingresso_cents / 100
            if not origem_informada:
                avisos.append(
                    f"Origem do deslocamento não informada. Saldo após o ingresso ({resultado_cartaz.preco_formatado}): "
                    f"R$ {saldo_pos_ingresso_reais:.2f}. Informe a origem para calcular o transporte e o custo total."
                )
            if not destino_informado:
                avisos.append(
                    f"Local do evento não identificado no cartaz nem no catálogo. Saldo após o ingresso ({resultado_cartaz.preco_formatado}): "
                    f"R$ {saldo_pos_ingresso_reais:.2f}. Informe o local ou endereço do evento para calcular o transporte."
                )
            avaliacao = FinancialAssessment(
                execution_id=execution_id,
                codigo=candidato.codigo,
                versao_proposta="v1-sem-transporte",
                tentativa=0,
                proposta=proposta_sem_transporte,
                resultado=financeiro,
            )
            motivo_pendente = (
                f"Evento do cartaz analisado com ingresso de {resultado_cartaz.preco_formatado}. "
                + ("Informe sua origem para estimar o transporte." if not origem_informada else "Informe o local do evento para estimar o transporte.")
            )
            sugestao = Suggestion(
                opcao=1,
                codigo=candidato.codigo,
                nome=candidato.nome,
                motivo=motivo_pendente,
                regiao_administrativa=candidato.regiao_administrativa,
                ambiente=candidato.ambiente,
                preco_entrada_centavos=preco_cents,
                transporte=None,
                custo_total_centavos=None,
                status_financeiro="dados_insuficientes",
                fonte_url=candidato.fonte_url,
                sessao_data=candidato.sessao_data,
                sessao_horario=candidato.sessao_horario,
                versao_proposta=avaliacao.versao_proposta,
                custos=financeiro,
                origem_preco=resultado_cartaz.origem_preco,
                origem_horario=resultado_cartaz.origem_horario,
            )
            return PlanResponse(
                session_id=session_id,
                sugestoes=[sugestao],
                clima=None,
                agentes=registros,
                avisos=avisos_unicos(avisos),
                llm="deterministico",
                execution_id=execution_id,
                avaliacoes_financeiras=[avaliacao],
                conciliacao_cartaz=resultado_cartaz,
                extracao_cartaz=extracao_ocr,
            )

        # 7. Avaliação Completa (com Transporte e Financeiro)
        dados, r, avaliacoes = await self._avaliar(
            pedido, [candidato], execution_id, 0, transportes=[transporte], ingresso_do_cartaz=ingresso_do_cartaz,
        )
        registros += r
        _, transporte, financeiro = dados[candidato.codigo]

        # 8. Montar motivo e resposta transparente com total e saldo/diferença
        total_cents = financeiro.total_centavos if financeiro and financeiro.total_centavos is not None else (preco_cents * pedido.participantes)
        total_reais = total_cents / 100
        orcamento_reais = pedido.orcamento_centavos / 100

        sessao_str = f"sessão das {sessao_escolhida.strftime('%H:%M')}" if sessao_escolhida else "sessão a confirmar"

        if financeiro and financeiro.status == "aprovado":
            sobra_cents = financeiro.saldo_restante_centavos or 0
            sobra_reais = sobra_cents / 100
            motivo = (
                f"Selecionada a {sessao_str}. O total estimado é de R$ {total_reais:.2f} "
                f"e sobram R$ {sobra_reais:.2f} do seu orçamento de R$ {orcamento_reais:.2f}."
            )
        elif financeiro and financeiro.status == "revisao_necessaria":
            falta_cents = financeiro.excedente_orcamento_centavos or (total_cents - pedido.orcamento_centavos)
            falta_reais = falta_cents / 100
            motivo = (
                f"Para a {sessao_str}, o total estimado é de R$ {total_reais:.2f}. "
                f"Faltam R$ {falta_reais:.2f} para o seu orçamento de R$ {orcamento_reais:.2f}."
            )
            avisos.append(
                f"Orçamento insuficiente para a {sessao_str}: faltam R$ {falta_reais:.2f} "
                f"(total estimado de R$ {total_reais:.2f} vs orçamento de R$ {orcamento_reais:.2f})."
            )
        else:
            motivo = f"Avaliação preliminar da {sessao_str}. Complete os dados para calcular o total."

        if sessao_escolhida is not None and disponibilidade.sair_apos is not None:
            motivo += " " + next(s.motivo for s in sessoes_avaliadas if s.horario == sessao_escolhida)

        if resultado_cartaz.divergencias:
            campos_div = ", ".join(dict.fromkeys(d.campo for d in resultado_cartaz.divergencias))
            motivo += f" Atenção: há divergência de {campos_div} entre o cartaz e o catálogo; confirme antes de concluir."

        sugestao = Suggestion(
            opcao=1,
            codigo=candidato.codigo,
            nome=candidato.nome,
            motivo=motivo,
            regiao_administrativa=candidato.regiao_administrativa,
            ambiente=candidato.ambiente,
            preco_entrada_centavos=preco_cents,
            transporte=transporte,
            custo_total_centavos=total_cents,
            status_financeiro=financeiro.status if financeiro else "nao_avaliado",
            fonte_url=candidato.fonte_url,
            sessao_data=candidato.sessao_data,
            sessao_horario=candidato.sessao_horario,
            versao_proposta=avaliacoes[0].versao_proposta if avaliacoes else None,
            custos=financeiro,
            origem_preco=resultado_cartaz.origem_preco,
            origem_horario=resultado_cartaz.origem_horario,
        )

        avisos += avisos_financeiros(avaliacoes)
        self.sessions.save(session_id, SessionState(
            pedido=pedido, sugestoes=[sugestao], candidatos=[candidato],
            financeiro={candidato.codigo: financeiro} if financeiro else {},
            clima=None, clima_por_regiao={}, execution_id=execution_id,
            transportes={candidato.codigo: transporte} if transporte else {},
            avaliacoes_financeiras=avaliacoes, avisos=avisos_unicos(avisos), conciliacao_cartaz=resultado_cartaz,
        ))

        return PlanResponse(
            session_id=session_id,
            sugestoes=[sugestao],
            clima=None,
            agentes=registros,
            avisos=avisos_unicos(avisos),
            llm="deterministico",
            execution_id=execution_id,
            avaliacoes_financeiras=avaliacoes,
            revisoes_realizadas=0,
            conciliacao_cartaz=resultado_cartaz,
            extracao_cartaz=extracao_ocr,
        )

    # ================================================================ Fase 2

    async def detalhar(self, pedido: DetailRequest) -> Itinerary:
        estado = self.sessions.get(pedido.session_id)
        if estado is None:
            raise AssistantError(404, "Sessão não encontrada ou expirada. Peça novas sugestões.")
        if pedido.opcao > len(estado.sugestoes):
            raise AssistantError(404, f"A sessão tem apenas {len(estado.sugestoes)} opção(ões).")

        sugestao = estado.sugestoes[pedido.opcao - 1]
        if estado.conciliacao_cartaz and estado.conciliacao_cartaz.status == StatusConciliacao.DIVERGENCIA:
            raise AssistantError(409, "A conciliação do cartaz ainda tem pendências. "
                                 "Confira os dados na fonte e refaça a consulta com um cartaz atualizado.")
        anterior = estado.financeiro.get(sugestao.codigo)
        if sugestao.status_financeiro != "aprovado" or anterior is None or anterior.status != "aprovado":
            raise AssistantError(409, "A opção não tem aprovação financeira. Complete os dados ou peça novas sugestões.")
        candidato = next(c for c in estado.candidatos if c.codigo == sugestao.codigo)
        inicio = inicio_sessao(candidato, estado.pedido, datetime.now(BRASILIA))
        execution_id = uuid.uuid4().hex
        filtros_chuva = filtros_eventos(estado.pedido, ambiente="coberto", execution_id=execution_id)
        cobertos = EventsAgent.filtrar_candidatos(estado.candidatos, filtros_chuva, [])
        reavaliar = [candidato, *(c for c in cobertos if c.codigo != candidato.codigo)]
        dados_atuais, registros, avaliacoes = await self._avaliar(
            estado.pedido, reavaliar, execution_id, 0, ingresso_do_cartaz=sugestao.origem_preco == "cartaz",
        )
        por_codigo = {a.codigo: a for a in avaliacoes}
        _, transporte, financeiro = dados_atuais[candidato.codigo]
        if financeiro is None or financeiro.status != "aprovado":
            pendencias = ", ".join(financeiro.dados_faltantes) if financeiro else "avaliação indisponível"
            raise AssistantError(409, f"A opção deixou de ter aprovação financeira ({pendencias or financeiro.status}). "
                                 "Peça novas sugestões para consultar os custos atualizados.")
        margem_chegada = 0
        if estado.pedido.cartaz is not None and candidato.sessao_horario is not None:
            disponibilidade = extrair_disponibilidade(estado.pedido.mensagem)
            tempo = transporte.tempo_estimado_min if transporte else None
            if disponibilidade.sair_apos is not None:
                sessao, _ = avaliar_sessoes([candidato.sessao_horario], disponibilidade, tempo, estado.pedido.data)
                if tempo is None or sessao is None:
                    raise AssistantError(409, "O tempo de deslocamento atualizado não permite confirmar a chegada à sessão.")
                margem_chegada = MARGEM_CHEGADA_MIN
        sugestao = montar_sugestao(pedido.opcao, candidato, transporte, financeiro, sugestao.motivo,
                                   por_codigo[candidato.codigo].versao_proposta,
                                   origem_preco=sugestao.origem_preco, origem_horario=sugestao.origem_horario)
        clima_por_regiao = dict(estado.clima_por_regiao)
        plano_b = plano_chuva(
            candidato, estado.pedido, [dados_atuais[c.codigo] for c in cobertos], por_codigo,
            clima_padrao=estado.clima, clima_por_regiao=clima_por_regiao,
        )
        if plano_b is None and estado.pedido.data >= datetime.now(BRASILIA).date():
            # A busca inicial pode ter excluído locais cobertos por ambiente ou por relevância.
            (eventos,), r = await self.gateway.em_paralelo([self.gateway.eventos(
                estado.pedido, execution_id=execution_id, ambiente="coberto", exclude_codigos=list(dados_atuais))])
            registros += r
            if eventos is not None:
                filtros_chuva.exclude_codigos = list(dados_atuais)
                novos = EventsAgent.filtrar_candidatos(eventos.candidatos, filtros_chuva, [])
                unicos = {c.codigo: c for c in novos if not injection_rule(c.model_dump(mode="json"))}
                if unicos:
                    candidatos_b = list(unicos.values())[:self.gateway.planner.max_candidates]
                    dados, r, novas_avaliacoes = await self._avaliar(
                        estado.pedido, candidatos_b, execution_id, 0)
                    registros += r
                    avaliacoes += novas_avaliacoes
                    plano_b = plano_chuva(
                        candidato, estado.pedido, list(dados.values()),
                        {a.codigo: a for a in novas_avaliacoes},
                        clima_padrao=estado.clima, clima_por_regiao=clima_por_regiao,
                    )
        if plano_b is None:
            plano_b = RainPlan(descricao="Nenhuma alternativa coberta teve disponibilidade, deslocamento e "
                                         "orçamento validados para o passeio.")
        clima_roteiro = clima_do_candidato(candidato, estado.clima, clima_por_regiao) or estado.clima
        avisos = estado.avisos + avisos_de_falha(registros) + avisos_financeiros(avaliacoes)
        if sugestao.versao_proposta != estado.sugestoes[pedido.opcao - 1].versao_proposta:
            avisos.append("Os custos foram atualizados e reavaliados antes de montar o roteiro.")

        self.llm.avisos.clear()
        if inicio is not None:
            with medir("planner_geracao", agente="planejador", tarefa="roteiro_sessao"):
                agora = datetime.now(BRASILIA)
                inicio_sessao(candidato, estado.pedido, agora)
                etapas, pendencias = roteiro_sessao(candidato, inicio, transporte, agora, margem_chegada_min=margem_chegada)
            avisos += pendencias
            origem = "deterministico"
        else:
            etapas, pendencias, origem = await self._roteiro_passeio(
                candidato, transporte, financeiro, estado, por_codigo[candidato.codigo],
                clima_roteiro=clima_roteiro,
            )
            avisos += pendencias

        if self.exibir_avisos_clima and clima_roteiro is not None and clima_roteiro.aviso:
            avisos.append(clima_roteiro.aviso)
        return Itinerary(
            session_id=pedido.session_id, opcao=pedido.opcao, passeio=sugestao, data=estado.pedido.data,
            participantes=estado.pedido.participantes, etapas=etapas, custos=financeiro,
            plano_b_chuva=plano_b, clima=clima_roteiro, avisos=avisos_unicos(avisos + self.llm.avisos), llm=origem,
            execution_id=execution_id, avaliacoes_financeiras=avaliacoes,
        )

    async def _roteiro_passeio(self, candidato: EventCandidate, transporte: TransportEstimate | None,
                              financeiro: FinancialResponse, estado: SessionState, avaliacao: FinancialAssessment,
                              *, clima_roteiro: WeatherForecast | None = None
                              ) -> tuple[list[ItineraryStep], list[str], str]:
        pedido = estado.pedido
        clima_efetivo = (clima_roteiro or estado.clima) if self.exibir_avisos_clima else None
        agenda, avisos = agenda_passeio(candidato, transporte, pedido, datetime.now(BRASILIA))
        if agenda is None or pedido.periodos_ocupados or periodo_pedido(pedido.mensagem):
            with medir("planner_geracao", agente="planejador", tarefa="roteiro"):
                etapas = roteiro_deterministico(candidato, pedido, agenda) if agenda is not None else []
            return etapas, avisos, "deterministico"

        referencia = roteiro_deterministico(candidato, pedido, agenda)
        dados = {
            "passeio": resumo_candidato(candidato, transporte, financeiro),
            "data": pedido.data.isoformat(), "origem": pedido.origem, "participantes": pedido.participantes,
            "clima": clima_efetivo.model_dump(mode="json") if clima_efetivo else None,
            "roteiro_referencia": [{**e.model_dump(), "tipo": tipo} for tipo, e in zip(MARCOS_ROTEIRO, referencia)],
        }
        try:
            roteiro, origem = await self.llm.gerar("roteiro", dados, RoteiroLLM)
            if injection_rule(roteiro.model_dump(mode="json")):
                raise LLMError("Resposta da LLM bloqueada pela verificação de segurança.")
            if roteiro_inclui_gasto_novo(roteiro.etapas, avaliacao.proposta):
                raise LLMError("O roteiro propôs alimentação ou extras fora da avaliação financeira.")
            agenda, avisos = agenda_passeio(candidato, transporte, pedido, datetime.now(BRASILIA))
            if agenda is None:
                return [], avisos, "deterministico"
            return validar_roteiro_passeio(roteiro.etapas, agenda), avisos, origem
        except LLMError as exc:
            with medir("planner_geracao", agente="planejador", tarefa="roteiro"):
                agenda, avisos = agenda_passeio(candidato, transporte, pedido, datetime.now(BRASILIA))
                if agenda is None:
                    return [], avisos, "deterministico"
                return (roteiro_deterministico(candidato, pedido, agenda),
                        [f"{exc} O roteiro foi montado por regra fixa."], "deterministico")


# ==================================================================== Regras determinísticas

def resumo_candidato(c: EventCandidate, t: TransportEstimate | None, f: FinancialResponse | None) -> dict:
    """Só o necessário para a LLM, com a descrição encurtada."""
    return {
        "codigo": c.codigo, "nome": c.nome, "categoria": c.categoria, "regiao": c.regiao_administrativa,
        "ambiente": c.ambiente, "descricao": c.descricao[:300], "horarios": c.horarios,
        "sessao_data": c.sessao_data.isoformat() if c.sessao_data else None,
        "sessao_horario": c.sessao_horario.isoformat() if c.sessao_horario else None,
        "duracao_estimada_minutos": c.duracao_estimada_minutos,
        "transporte": t.model_dump(mode="json") if t else None,
        "status_financeiro": f.status if f else "nao_avaliado",
        "custo_total_centavos": f.total_centavos if f else None,
        "custos": f.model_dump(mode="json") if f else None,
    }


def montar_sugestao(opcao: int, c: EventCandidate, t: TransportEstimate | None,
                    f: FinancialResponse | None, motivo: str, versao: str | None = None,
                    origem_preco: Literal["catalogo", "cartaz", "divergente", "desconhecido"] | None = None,
                    origem_horario: Literal["catalogo", "cartaz", "divergente", "desconhecido"] | None = None) -> Suggestion:
    return Suggestion(
        opcao=opcao, codigo=c.codigo, nome=c.nome, motivo=motivo, regiao_administrativa=c.regiao_administrativa,
        ambiente=c.ambiente, preco_entrada_centavos=preco_entrada(c).valor_centavos, transporte=t,
        custo_total_centavos=f.total_centavos if f else None,
        status_financeiro=f.status if f else "nao_avaliado", fonte_url=c.fonte_url,
        sessao_data=c.sessao_data, sessao_horario=c.sessao_horario,
        versao_proposta=versao, custos=f,
        origem_preco=origem_preco, origem_horario=origem_horario,
    )


def plano_chuva(escolhido: EventCandidate, pedido: PlanRequest,
                dados: list[tuple[EventCandidate, TransportEstimate | None, FinancialResponse | None]],
                avaliacoes: dict[str, FinancialAssessment], *,
                clima_padrao: WeatherForecast | None = None,
                clima_por_regiao: dict[str, WeatherForecast] | None = None) -> RainPlan | None:
    agora = datetime.now(BRASILIA)
    for candidato, transporte, financeiro in sorted(dados, key=lambda item: item[0].codigo != escolhido.codigo):
        if transporte is None or financeiro is None or financeiro.status != "aprovado":
            continue
        horario = horario_plano_chuva(candidato, pedido, transporte, agora)
        if horario is None:
            continue
        prefixo = "O passeio escolhido já é coberto" if candidato.codigo == escolhido.codigo else "Alternativa coberta"
        descricao = f"{prefixo}: {candidato.nome} ({candidato.regiao_administrativa})."
        if candidato.sessao_horario is not None:
            descricao += f" Sessão às {horario:%H:%M}."
        elif candidato.codigo != escolhido.codigo:
            descricao += f" Chegada sugerida às {horario:%H:%M}."
        if not candidato.duracao_estimada_minutos or candidato.duracao_estimada_minutos < 0:
            descricao += " Duração e horário de retorno a confirmar."
        clima_b = clima_do_candidato(candidato, clima_padrao, clima_por_regiao)
        return RainPlan(codigo=candidato.codigo, nome=candidato.nome, descricao=descricao, transporte=transporte,
                        custos=financeiro, versao_proposta=avaliacoes[candidato.codigo].versao_proposta,
                        clima=clima_b)
    return None


def avisos_financeiros(avaliacoes: list[FinancialAssessment]) -> list[str]:
    avisos = []
    for avaliacao in avaliacoes:
        f = avaliacao.resultado
        if f is None:
            avisos.append(f"{avaliacao.codigo}: sem avaliação financeira; a opção não pode ser confirmada.")
        elif f.status == "dados_insuficientes":
            avisos.append(f"{avaliacao.codigo}: complete {', '.join(f.dados_faltantes)}. "
                          f"O subtotal conhecido de {f.total_conhecido_centavos} centavos não é o total definitivo.")
        elif f.status == "revisao_necessaria":
            avisos.append(f"{avaliacao.codigo}: excede o orçamento em {f.excedente_orcamento_centavos} centavos.")
        if f and any(c.tipo_valor == "estimado" for c in f.custos_discriminados):
            avisos.append(f"{avaliacao.codigo}: o cálculo inclui estimativas identificadas nos itens de custo.")
        if f and any("volta, estimada igual à ida" in c.descricao for c in f.custos_discriminados):
            avisos.append(f"{avaliacao.codigo}: o custo da volta foi estimado igual ao da ida.")
    return avisos


def avisos_de_falha(registros: list[AgentStatus]) -> list[str]:
    falhas = sorted({r.agente for r in registros if r.situacao != "ok"})
    return [f"Agente {NOMES[a]} indisponível: o Planejador seguiu sem parte dos dados dele." for a in falhas]


def avisos_unicos(avisos: list[str]) -> list[str]:
    return list(dict.fromkeys(a for a in avisos if a))
