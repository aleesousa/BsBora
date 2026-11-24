"""Fluxo do Agente Planejador.

Fase 1 (planejar): Eventos seleciona candidatos do catálogo com apoio do RAG e
do clima. O transporte e o orçamento são calculados para cada opção. O agente
Financeiro orienta a revisão e o Planejador apresenta até 3 opções aprovadas.

Fase 2 (detalhar): recupera a opção escolhida da sessão e monta o roteiro do dia,
com horários, custos, transporte e um plano B coberto para chuva.
"""

from datetime import datetime
import uuid

import httpx

from ...config import Settings
from ...errors import AssistantError
from ...security import injection_rule, reject_injection
from ..contracts import EventCandidate, FinancialResponse, WeatherForecast
from ..events import EventsAgent, clima_do_candidato, ordenar_candidatos
from ..weather import normalize_ra_name, resolve_ra
from .agents import AgentGateway, aceita_coberto_com_chuva, filtros_eventos, periodo_pedido, regiao_destino
from .config import PlannerSettings
from .eventos_llm import AnaliseEventos, EventosLLM, selecao_deterministica
from .financial_proposals import (
    preco_entrada, proposta_financeira, roteiro_inclui_gasto_novo, versao_proposta,
)
from .financeiro_llm import FinanceiroLLM, OrientacaoFinanceira
from .llm import LLMError, MARCOS_ROTEIRO, PlannerLLM, ProximoPassoLLM, RoteiroLLM, SugestoesLLM
from .observability import medir
from .roteiros import (
    BRASILIA, agenda_passeio, horario_plano_chuva, inicio_sessao, roteiro_deterministico, roteiro_sessao,
    validar_roteiro_passeio,
)
from .schemas import (
    AgentStatus, DetailRequest, FinancialAssessment, Itinerary, ItineraryStep, PlanRequest, PlanResponse,
    RainPlan, SessionState, Suggestion, TransportEstimate,
)
from .sessions import SessionStore, store

NOMES = {"rag": "RAG", "eventos": "Eventos", "clima": "Clima", "transporte": "Transporte", "financeiro": "Financeiro"}


class Planner:
    def __init__(self, gateway: AgentGateway, llm: PlannerLLM, sessions: SessionStore):
        self.gateway = gateway
        self.llm = llm
        self.sessions = sessions
        self.eventos_llm = EventosLLM(llm.ollama, gateway.planner.events_model)
        self.financeiro_llm = FinanceiroLLM(llm.ollama, gateway.planner.financial_model)

    @classmethod
    def from_settings(cls, client: httpx.AsyncClient | None, settings: Settings | None,
                      planner_settings: PlannerSettings | None = None, *, sessions: SessionStore = store) -> "Planner":
        planner_settings = planner_settings or PlannerSettings.from_env(
            default_agents_mode="real" if settings is not None else "mock")
        return cls(AgentGateway(planner_settings, client, settings),
                   PlannerLLM(planner_settings, client, settings), sessions)

    # ================================================================ Fase 1

    async def planejar(self, pedido: PlanRequest) -> PlanResponse:
        reject_injection(pedido.model_dump(mode="json"), source="request")
        if pedido.catalog_source is not None:
            self.gateway.settings.check_catalog(pedido.catalog_source, pedido.catalog_tables or [pedido.catalog_table])
        session_id = pedido.session_id or self.sessions.new_id()
        execution_id = uuid.uuid4().hex
        self.llm.avisos.clear()
        registros: list[AgentStatus] = []
        avisos: list[str] = []
        if pedido.catalog_source == "demo":
            avisos.append("Este planejamento usa o catálogo fictício de demonstração.")
        analises_eventos: list[AnaliseEventos] = []
        orientacoes_financeiras: list[OrientacaoFinanceira] = []
        clima_por_regiao: dict[str, WeatherForecast] = {}
        regioes_consultadas: set[str] = set()
        clima: WeatherForecast | None = None
        ambiente = None

        (ranking,), r = await self.gateway.em_paralelo([self.gateway.rag(pedido)])
        registros += r
        if aceita_coberto_com_chuva(pedido):
            clima = await self._atualizar_clima_destinos(
                pedido, [], clima_por_regiao, regioes_consultadas, registros, avisos
            )
            if clima is not None and (clima.chove or clima.chove_preventivo):
                ambiente = "coberto"
                avisos.append("Com chuva prevista, buscamos os locais cobertos que você aceitou como alternativa.")
        (eventos,), r = await self.gateway.em_paralelo([
            self.gateway.eventos(pedido, execution_id=execution_id, ranking=ranking, clima=clima, ambiente=ambiente)])
        registros += r
        if eventos is not None:
            avisos += eventos.mensagens_aviso

        unicos = {c.codigo: c for c in eventos.candidatos} if eventos else {}
        clima = await self._atualizar_clima_destinos(
            pedido, list(unicos.values()), clima_por_regiao, regioes_consultadas, registros, avisos,
            clima_atual=clima,
        )

        candidatos = await self._selecionar_eventos(
            pedido, list(unicos.values()), ranking, clima, analises_eventos, avisos,
            tentativa=0, clima_por_regiao=clima_por_regiao,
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
        while candidatos:
            novos_dados, r, novas_avaliacoes = await self._avaliar(pedido, candidatos, execution_id, revisoes)
            dados.update(novos_dados)
            registros += r
            avaliacoes += novas_avaliacoes

            reprovados = {codigo: f for codigo, (_, _, f) in dados.items() if f and f.status == "revisao_necessaria"}
            total_aprovados = sum(f is not None and f.status == "aprovado" for _, _, f in dados.values())
            buscar_alternativa = bool(reprovados) and total_aprovados < 3 and revisoes < self.gateway.planner.max_revision_rounds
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
            avisos += alternativas.mensagens_aviso
            novos = {c.codigo: c for c in alternativas.candidatos if c.codigo not in dados}
            clima = await self._atualizar_clima_destinos(
                pedido, list(novos.values()), clima_por_regiao, regioes_consultadas, registros, avisos,
                clima_atual=clima,
            )
            candidatos = await self._selecionar_eventos(
                pedido, list(novos.values()), ranking, clima, analises_eventos, avisos, tentativa=revisoes,
                revisao={"codigo_reprovado": referencia, "restricoes": restricoes.model_dump(mode="json"),
                         "prioridade": orientacao.prioridade if orientacao else "menor_custo_total"},
                clima_por_regiao=clima_por_regiao,
            )
            if not candidatos:
                avisos.append("A busca de revisão não encontrou novos candidatos.")

        aprovados = {codigo: item for codigo, item in dados.items() if item[2] and item[2].status == "aprovado"}
        if aprovados:
            escolhidos, origem_llm = await self._escolher(
                pedido, aprovados, clima, analises_eventos, orientacoes_financeiras)
        else:
            escolhidos = []
            orientacao, origem_llm = await self._orientar_sem_sugestoes(pedido, avaliacoes, registros)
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
        return self._resposta_fase1(session_id, execution_id, pedido, sugestoes, dados, avaliacoes,
                                    clima, registros, avisos, origem_llm, revisoes, analises_eventos,
                                    orientacoes_financeiras, clima_por_regiao=clima_por_regiao)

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
                    if prev.aviso:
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
                                  tentativa, revisao=None, clima_por_regiao=None):
        ordenados = ordenar_candidatos(
            candidatos, ranking, clima, pedido.mensagem, clima_por_regiao=clima_por_regiao
        )
        clima_contexto = (
            clima_do_candidato(ordenados[0], clima, clima_por_regiao) if ordenados else clima
        )
        limite = self.gateway.planner.max_candidates
        por_codigo = {c.codigo: c for c in ordenados}
        usa_llm = self.gateway.planner.llm_mode != "fake" and bool(ordenados)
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

    async def _avaliar(self, pedido, candidatos, execution_id, tentativa):
        """Cada candidato recebe transporte próprio e uma nova avaliação da proposta completa."""
        transportes, r = await self.gateway.em_paralelo(
            [self.gateway.transporte(pedido, c) for c in candidatos])
        propostas = [proposta_financeira(pedido, c, t) for c, t in zip(candidatos, transportes)]
        financeiros, rf = await self.gateway.em_paralelo([self.gateway.financeiro(p) for p in propostas])
        avaliacoes = [FinancialAssessment(
            execution_id=execution_id, codigo=c.codigo, tentativa=tentativa, proposta=p,
            versao_proposta=versao_proposta(pedido, c, t, p), resultado=f,
        ) for c, t, p, f in zip(candidatos, transportes, propostas, financeiros)]
        dados = {c.codigo: (c, t, f) for c, t, f in zip(candidatos, transportes, financeiros)}
        return dados, r + rf, avaliacoes

    async def _orientar_sem_sugestoes(self, pedido: PlanRequest, avaliacoes: list[FinancialAssessment],
                                      registros: list[AgentStatus]) -> tuple[str, str]:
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

    def _resposta_fase1(self, session_id, execution_id, pedido, sugestoes, dados, avaliacoes, clima,
                        registros, avisos, origem_llm, revisoes, analises_eventos, orientacoes_financeiras, *,
                        clima_por_regiao: dict[str, WeatherForecast] | None = None) -> PlanResponse:
        avisos = avisos_unicos(avisos + avisos_de_falha(registros))
        self.sessions.save(session_id, SessionState(
            pedido=pedido, sugestoes=sugestoes, candidatos=[c for c, _, _ in dados.values()],
            financeiro={codigo: f for codigo, (_, _, f) in dados.items() if f is not None}, clima=clima,
            clima_por_regiao=clima_por_regiao or {},
            execution_id=execution_id, transportes={codigo: t for codigo, (_, t, _) in dados.items()},
            avaliacoes_financeiras=avaliacoes, avisos=avisos))
        return PlanResponse(session_id=session_id, sugestoes=sugestoes, clima=clima, agentes=registros,
                            avisos=avisos, llm=origem_llm, execution_id=execution_id,
                            avaliacoes_financeiras=avaliacoes, revisoes_realizadas=revisoes,
                            analises_eventos=analises_eventos, orientacoes_financeiras=orientacoes_financeiras,
                            modelo_planejador=self.llm.ollama.modelo if origem_llm == "ollama" else None)

    # ================================================================ Fase 2

    async def detalhar(self, pedido: DetailRequest) -> Itinerary:
        estado = self.sessions.get(pedido.session_id)
        if estado is None:
            raise AssistantError(404, "Sessão não encontrada ou expirada. Peça novas sugestões.")
        if pedido.opcao > len(estado.sugestoes):
            raise AssistantError(404, f"A sessão tem apenas {len(estado.sugestoes)} opção(ões).")

        sugestao = estado.sugestoes[pedido.opcao - 1]
        anterior = estado.financeiro.get(sugestao.codigo)
        if sugestao.status_financeiro != "aprovado" or anterior is None or anterior.status != "aprovado":
            raise AssistantError(409, "A opção não tem aprovação financeira. Complete os dados ou peça novas sugestões.")
        candidato = next(c for c in estado.candidatos if c.codigo == sugestao.codigo)
        inicio = inicio_sessao(candidato, estado.pedido, datetime.now(BRASILIA))
        execution_id = uuid.uuid4().hex
        filtros_chuva = filtros_eventos(estado.pedido, ambiente="coberto", execution_id=execution_id)
        cobertos = EventsAgent.filtrar_candidatos(estado.candidatos, filtros_chuva, [])
        reavaliar = [candidato, *(c for c in cobertos if c.codigo != candidato.codigo)]
        dados_atuais, registros, avaliacoes = await self._avaliar(estado.pedido, reavaliar, execution_id, 0)
        por_codigo = {a.codigo: a for a in avaliacoes}
        _, transporte, financeiro = dados_atuais[candidato.codigo]
        if financeiro is None or financeiro.status != "aprovado":
            pendencias = ", ".join(financeiro.dados_faltantes) if financeiro else "avaliação indisponível"
            raise AssistantError(409, f"A opção deixou de ter aprovação financeira ({pendencias or financeiro.status}). "
                                 "Peça novas sugestões para consultar os custos atualizados.")
        sugestao = montar_sugestao(pedido.opcao, candidato, transporte, financeiro, sugestao.motivo,
                                   por_codigo[candidato.codigo].versao_proposta)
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
                etapas, pendencias = roteiro_sessao(candidato, inicio, transporte, agora)
            avisos += pendencias
            origem = "deterministico"
        else:
            etapas, pendencias, origem = await self._roteiro_passeio(
                candidato, transporte, financeiro, estado, por_codigo[candidato.codigo],
                clima_roteiro=clima_roteiro,
            )
            avisos += pendencias

        if clima_roteiro is not None and clima_roteiro.aviso:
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
        clima_efetivo = clima_roteiro or estado.clima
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
                    f: FinancialResponse | None, motivo: str, versao: str | None = None) -> Suggestion:
    return Suggestion(
        opcao=opcao, codigo=c.codigo, nome=c.nome, motivo=motivo, regiao_administrativa=c.regiao_administrativa,
        ambiente=c.ambiente, preco_entrada_centavos=preco_entrada(c).valor_centavos, transporte=t,
        custo_total_centavos=f.total_centavos if f else None,
        status_financeiro=f.status if f else "nao_avaliado", fonte_url=c.fonte_url,
        sessao_data=c.sessao_data, sessao_horario=c.sessao_horario,
        versao_proposta=versao, custos=f,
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
