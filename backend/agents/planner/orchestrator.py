"""Fluxo do Agente Planejador.

Fase 1 (planejar): consulta os agentes em 3 etapas, cada uma em paralelo:
  1. RAG + Eventos + Clima       (não dependem de nada)
  2. Transporte, por candidato   (precisa do endereço vindo do Eventos)
  3. Financeiro, por candidato   (precisa do preço e do custo de transporte)
Depois, a LLM escolhe 3 candidatos e explica o motivo. Custos e dados factuais
vêm sempre dos agentes, nunca da LLM.

Fase 2 (detalhar): recupera a opção escolhida da sessão e monta o roteiro do dia,
com horários, custos, transporte e um plano B coberto para chuva.
"""

from datetime import datetime, timedelta

from ...errors import AssistantError
from ...security import injection_rule, reject_injection
from ..contracts import EventCandidate, FinancialCost, FinancialRequest, FinancialResponse
from .agents import AgentGateway
from .llm import LLMError, PlannerLLM, RoteiroLLM, SugestoesLLM
from .schemas import (
    AgentStatus, DetailRequest, Itinerary, ItineraryStep, PlanRequest, PlanResponse,
    RainPlan, SessionState, Suggestion, TransportEstimate,
)
from .sessions import SessionStore

NOMES = {"rag": "RAG", "eventos": "Eventos", "clima": "Clima", "transporte": "Transporte", "financeiro": "Financeiro"}


class Planner:
    def __init__(self, gateway: AgentGateway, llm: PlannerLLM, sessions: SessionStore):
        self.gateway = gateway
        self.llm = llm
        self.sessions = sessions

    # ================================================================ Fase 1

    async def planejar(self, pedido: PlanRequest) -> PlanResponse:
        reject_injection(pedido.model_dump(mode="json"), source="request")
        session_id = pedido.session_id or self.sessions.new_id()
        registros: list[AgentStatus] = []
        avisos: list[str] = []

        # Etapa 1: RAG, Eventos e Clima ao mesmo tempo.
        (ranking, eventos, clima), r = await self.gateway.em_paralelo([
            self.gateway.rag(pedido), self.gateway.eventos(pedido), self.gateway.clima(pedido)])
        registros += r
        if eventos is not None:
            avisos += eventos.mensagens_aviso
        if clima is not None and clima.aviso:
            avisos.append(clima.aviso)

        candidatos = ordenar(eventos.candidatos if eventos else [], ranking, clima)[: self.gateway.planner.max_candidates]
        if not candidatos:
            avisos.append("Sem candidatos do Agente de Eventos: não foi possível sugerir passeios."
                          if eventos is None else "Nenhum passeio atendeu aos filtros do pedido.")
            return self._resposta_fase1(session_id, pedido, [], [], {}, clima, registros, avisos, "deterministico")
        reject_injection([c.model_dump(mode="json") for c in candidatos], source="catalog")

        # Etapa 2: Transporte para cada candidato.
        transportes, r = await self.gateway.em_paralelo(
            [self.gateway.transporte(pedido, c) for c in candidatos])
        registros += r

        # Etapa 3: Financeiro para cada candidato.
        propostas = [proposta_financeira(pedido, c, t) for c, t in zip(candidatos, transportes)]
        financeiros, r = await self.gateway.em_paralelo([self.gateway.financeiro(p) for p in propostas])
        registros += r

        dados = {c.codigo: (c, t, f) for c, t, f in zip(candidatos, transportes, financeiros)}
        escolhidos, origem_llm = await self._escolher(pedido, dados, clima)
        sugestoes = [montar_sugestao(i + 1, *dados[codigo], motivo) for i, (codigo, motivo) in enumerate(escolhidos)]

        avisos += self.llm.avisos
        if any(t is not None for t in transportes):
            avisos.append("O custo da volta foi estimado igual ao da ida.")
        financeiro_por_codigo = {c: f for c, (_, _, f) in dados.items() if f is not None}
        return self._resposta_fase1(session_id, pedido, sugestoes, candidatos, financeiro_por_codigo,
                                    clima, registros, avisos, origem_llm)

    async def _escolher(self, pedido, dados, clima) -> tuple[list[tuple[str, str]], str]:
        """Pede 3 escolhas à LLM e completa ou substitui o que vier inválido."""
        resumo = {
            "pedido": pedido.model_dump(mode="json", exclude={"session_id"}),
            "clima": clima.model_dump(mode="json") if clima else None,
            "candidatos": [resumo_candidato(c, t, f) for c, t, f in dados.values()],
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
        except LLMError as exc:
            self.llm.avisos.append(f"{exc} As sugestões foram escolhidas por regra fixa.")
            origem = "deterministico"

        # Completa até 3 priorizando quem cabe no orçamento, na ordem de relevância.
        for codigo, (_, _, financeiro) in sorted(dados.items(), key=lambda kv: prioridade_financeira(kv[1][2])):
            if len(escolhidos) == 3:
                break
            if codigo not in {c for c, _ in escolhidos}:
                escolhidos.append((codigo, "Escolhido por regra: combina com os filtros e com o orçamento."))
        return escolhidos[:3], origem

    def _resposta_fase1(self, session_id, pedido, sugestoes, candidatos, financeiros, clima,
                        registros, avisos, origem_llm) -> PlanResponse:
        self.sessions.save(session_id, SessionState(
            pedido=pedido, sugestoes=sugestoes, candidatos=candidatos, financeiro=financeiros, clima=clima))
        return PlanResponse(session_id=session_id, sugestoes=sugestoes, clima=clima, agentes=registros,
                            avisos=avisos_unicos(avisos + avisos_de_falha(registros)), llm=origem_llm)

    # ================================================================ Fase 2

    async def detalhar(self, pedido: DetailRequest) -> Itinerary:
        estado = self.sessions.get(pedido.session_id)
        if estado is None:
            raise AssistantError(404, "Sessão não encontrada ou expirada. Peça novas sugestões.")
        if pedido.opcao > len(estado.sugestoes):
            raise AssistantError(404, f"A sessão tem apenas {len(estado.sugestoes)} opção(ões).")

        sugestao = estado.sugestoes[pedido.opcao - 1]
        candidato = next(c for c in estado.candidatos if c.codigo == sugestao.codigo)
        plano_b = plano_chuva(candidato, estado.candidatos)
        financeiro = estado.financeiro.get(sugestao.codigo)
        avisos: list[str] = []

        dados = {
            "passeio": resumo_candidato(candidato, sugestao.transporte, financeiro),
            "data": estado.pedido.data.isoformat(), "origem": estado.pedido.origem,
            "participantes": estado.pedido.participantes,
            "clima": estado.clima.model_dump(mode="json") if estado.clima else None,
            "alternativa_coberta": plano_b.model_dump(mode="json"),
        }
        self.llm.avisos.clear()
        try:
            roteiro, origem = await self.llm.gerar("roteiro", dados, RoteiroLLM)
            if injection_rule(roteiro.model_dump(mode="json")):
                raise LLMError("Resposta da LLM bloqueada pela verificação de segurança.")
            etapas = sorted((ItineraryStep(**e.model_dump()) for e in roteiro.etapas), key=lambda e: e.horario)
            plano_b = plano_b.model_copy(update={"descricao": roteiro.plano_b})
        except LLMError as exc:
            avisos.append(f"{exc} O roteiro foi montado por regra fixa.")
            etapas, origem = roteiro_deterministico(candidato, sugestao.transporte), "deterministico"

        if estado.clima is not None and estado.clima.aviso:
            avisos.append(estado.clima.aviso)
        return Itinerary(
            session_id=pedido.session_id, opcao=pedido.opcao, passeio=sugestao, data=estado.pedido.data,
            participantes=estado.pedido.participantes, etapas=etapas, custos=financeiro,
            plano_b_chuva=plano_b, clima=estado.clima, avisos=avisos_unicos(avisos + self.llm.avisos), llm=origem,
        )


# ==================================================================== Regras determinísticas

def ordenar(candidatos: list[EventCandidate], ranking: list[str] | None, clima) -> list[EventCandidate]:
    """Ordena pela relevância do RAG e, se houver chuva prevista, põe os cobertos antes."""
    posicao = {codigo: i for i, codigo in enumerate(ranking or [])}
    chove = bool(clima and clima.chove)
    return sorted(candidatos, key=lambda c: (
        0 if not chove or c.ambiente == "coberto" or c.tipo == "cinema" else 1,
        posicao.get(c.codigo, len(posicao)),
    ))


def proposta_financeira(pedido: PlanRequest, candidato: EventCandidate,
                        transporte: TransportEstimate | None) -> FinancialRequest:
    """Monta a proposta no formato do Agente Financeiro. Dado ausente vira null, nunca zero."""
    trecho = transporte.custo_trecho_centavos if transporte else None
    return FinancialRequest(
        participantes=pedido.participantes, orcamento_disponivel_centavos=pedido.orcamento_centavos,
        custos=[
            FinancialCost(descricao=f"Entrada: {candidato.nome}"[:300], categoria="entradas",
                          valor_centavos=candidato.preco_minimo_centavos,
                          incidencia=candidato.custo_base_tipo if candidato.preco_minimo_centavos is not None else None),
            FinancialCost(descricao="Transporte (ida)", categoria="transporte",
                          valor_centavos=trecho, incidencia="grupo" if trecho is not None else None),
            FinancialCost(descricao="Transporte (volta, estimada igual à ida)", categoria="transporte",
                          valor_centavos=trecho, incidencia="grupo" if trecho is not None else None),
        ],
    )


def prioridade_financeira(financeiro: FinancialResponse | None) -> int:
    ordem = {"aprovado": 0, "dados_insuficientes": 1, "revisao_necessaria": 2}
    return ordem.get(financeiro.status, 3) if financeiro else 1


def resumo_candidato(c: EventCandidate, t: TransportEstimate | None, f: FinancialResponse | None) -> dict:
    """Só o necessário para a LLM, com a descrição encurtada."""
    return {
        "codigo": c.codigo, "nome": c.nome, "categoria": c.categoria, "regiao": c.regiao_administrativa,
        "ambiente": c.ambiente, "descricao": c.descricao[:300], "horarios": c.horarios,
        "duracao_estimada_minutos": c.duracao_estimada_minutos,
        "transporte": t.model_dump(mode="json") if t else None,
        "status_financeiro": f.status if f else "nao_avaliado",
        "custo_total_centavos": f.total_centavos if f else None,
    }


def montar_sugestao(opcao: int, c: EventCandidate, t: TransportEstimate | None,
                    f: FinancialResponse | None, motivo: str) -> Suggestion:
    return Suggestion(
        opcao=opcao, codigo=c.codigo, nome=c.nome, motivo=motivo, regiao_administrativa=c.regiao_administrativa,
        ambiente=c.ambiente, preco_entrada_centavos=c.preco_minimo_centavos, transporte=t,
        custo_total_centavos=f.total_centavos if f else None,
        status_financeiro=f.status if f else "nao_avaliado", fonte_url=c.fonte_url,
    )


def plano_chuva(escolhido: EventCandidate, candidatos: list[EventCandidate]) -> RainPlan:
    if escolhido.ambiente == "coberto" or escolhido.tipo == "cinema":
        return RainPlan(codigo=escolhido.codigo, nome=escolhido.nome,
                        descricao="O passeio escolhido já é coberto; a chuva não deve atrapalhar a visita.")
    for c in candidatos:
        if c.codigo != escolhido.codigo and (c.ambiente == "coberto" or c.tipo == "cinema"):
            return RainPlan(codigo=c.codigo, nome=c.nome,
                            descricao=f"Se chover, troque por {c.nome} ({c.regiao_administrativa}), que é coberto.")
    return RainPlan(descricao="Nenhuma alternativa coberta entre os candidatos; considere adiar o passeio.")


def roteiro_deterministico(c: EventCandidate, t: TransportEstimate | None) -> list[ItineraryStep]:
    """Roteiro simples usado quando a LLM não responde ou responde fora do formato."""
    saida = datetime(2000, 1, 1, 9, 0)
    deslocamento = timedelta(minutes=t.tempo_estimado_min if t and t.tempo_estimado_min else 30)
    duracao = timedelta(minutes=c.duracao_estimada_minutos or 120)
    chegada = saida + deslocamento
    fim = chegada + duracao
    meio = f" de {t.meio}" if t else ""
    return [
        ItineraryStep(horario=saida.strftime("%H:%M"), atividade=f"Saída{meio}",
                      observacao=f"Cerca de {int(deslocamento.total_seconds() // 60)} min de deslocamento."),
        ItineraryStep(horario=chegada.strftime("%H:%M"), atividade=f"Chegada em {c.nome}", observacao=c.horarios),
        ItineraryStep(horario=fim.strftime("%H:%M"), atividade="Retorno para casa", observacao=None),
    ]


def avisos_de_falha(registros: list[AgentStatus]) -> list[str]:
    falhas = sorted({r.agente for r in registros if r.situacao != "ok"})
    return [f"Agente {NOMES[a]} indisponível: o Planejador seguiu sem parte dos dados dele." for a in falhas]


def avisos_unicos(avisos: list[str]) -> list[str]:
    return list(dict.fromkeys(a for a in avisos if a))
