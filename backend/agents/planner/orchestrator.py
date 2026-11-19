"""Fluxo do Agente Planejador.

Fase 1 (planejar): consulta os agentes em 3 etapas, cada uma em paralelo:
  1. RAG + Eventos + Clima       (não dependem de nada)
  2. Transporte, por candidato   (precisa do endereço vindo do Eventos)
  3. Financeiro, por candidato   (precisa do preço e do custo de transporte)
Depois, a LLM escolhe até 3 candidatos aprovados e explica o motivo. Custos e dados factuais
vêm sempre dos agentes, nunca da LLM.

Fase 2 (detalhar): recupera a opção escolhida da sessão e monta o roteiro do dia,
com horários, custos, transporte e um plano B coberto para chuva.
"""

from datetime import datetime, timedelta
import uuid

from ...errors import AssistantError
from ...security import injection_rule, reject_injection
from ..contracts import EventCandidate, FinancialResponse
from .agents import AgentGateway
from .financial_proposals import (
    preco_entrada, proposta_financeira, roteiro_inclui_gasto_novo, versao_proposta,
)
from .llm import LLMError, PlannerLLM, RoteiroLLM, SugestoesLLM
from .schemas import (
    AgentStatus, DetailRequest, FinancialAssessment, Itinerary, ItineraryStep, PlanRequest, PlanResponse,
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
        execution_id = uuid.uuid4().hex
        self.llm.avisos.clear()
        registros: list[AgentStatus] = []
        avisos: list[str] = []

        # Etapa 1: RAG, Eventos e Clima ao mesmo tempo.
        (ranking, eventos, clima), r = await self.gateway.em_paralelo([
            self.gateway.rag(pedido), self.gateway.eventos(pedido, execution_id=execution_id), self.gateway.clima(pedido)])
        registros += r
        if eventos is not None:
            avisos += eventos.mensagens_aviso
        if clima is not None and clima.aviso:
            avisos.append(clima.aviso)

        unicos = {c.codigo: c for c in eventos.candidatos} if eventos else {}
        candidatos = ordenar(list(unicos.values()), ranking, clima)[: self.gateway.planner.max_candidates]
        if not candidatos:
            avisos.append("Sem candidatos do Agente de Eventos: não foi possível sugerir passeios."
                          if eventos is None else "Nenhum passeio atendeu aos filtros do pedido.")
            return self._resposta_fase1(session_id, execution_id, pedido, [], {}, [], clima,
                                        registros, avisos, "deterministico", 0)
        reject_injection([c.model_dump(mode="json") for c in candidatos], source="catalog")

        dados, r, avaliacoes = await self._avaliar(pedido, candidatos, execution_id, 0)
        registros += r
        revisoes = 0
        while revisoes < self.gateway.planner.max_revision_rounds:
            reprovados = [f for _, _, f in dados.values() if f and f.status == "revisao_necessaria"]
            if sum(f is not None and f.status == "aprovado" for _, _, f in dados.values()) >= 3 or not reprovados:
                break
            revisoes += 1
            restricoes = reprovados[0].restricoes_nova_proposta
            avisos.append(f"Revisão financeira {revisoes}: manter {pedido.participantes} participantes e teto de "
                          f"{pedido.orcamento_centavos} centavos; buscar outra opção após a reprovação.")
            (alternativas,), r = await self.gateway.em_paralelo([self.gateway.eventos(
                pedido, execution_id=execution_id, exclude_codigos=list(dados), restricoes=restricoes)])
            registros += r
            if alternativas is None:
                break
            avisos += alternativas.mensagens_aviso
            novos = ordenar([c for c in alternativas.candidatos if c.codigo not in dados], ranking, clima)
            novos = list({c.codigo: c for c in novos}.values())[:self.gateway.planner.max_candidates]
            if not novos:
                avisos.append("A busca de revisão não encontrou novos candidatos.")
                break
            reject_injection([c.model_dump(mode="json") for c in novos], source="catalog")
            novos_dados, r, novas_avaliacoes = await self._avaliar(pedido, novos, execution_id, revisoes)
            dados.update(novos_dados)
            registros += r
            avaliacoes += novas_avaliacoes

        escolhidos, origem_llm = await self._escolher(pedido, dados, clima)
        por_codigo = {a.codigo: a for a in avaliacoes}
        sugestoes = [montar_sugestao(i + 1, *dados[codigo], motivo, por_codigo[codigo].versao_proposta)
                    for i, (codigo, motivo) in enumerate(escolhidos)]
        if not sugestoes:
            avisos.append("Nenhuma opção recebeu aprovação financeira. Complete as pendências ou peça outro planejamento.")
        elif len(sugestoes) < 3:
            avisos.append(f"Somente {len(sugestoes)} opção(ões) receberam aprovação financeira.")
        if revisoes == self.gateway.planner.max_revision_rounds and any(
                f and f.status == "revisao_necessaria" for _, _, f in dados.values()):
            avisos.append(f"Busca de alternativas encerrada no limite de {revisoes} revisão(ões).")
        avisos += self.llm.avisos + avisos_financeiros(avaliacoes)
        return self._resposta_fase1(session_id, execution_id, pedido, sugestoes, dados, avaliacoes,
                                    clima, registros, avisos, origem_llm, revisoes)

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

    async def _escolher(self, pedido, dados, clima) -> tuple[list[tuple[str, str]], str]:
        """A LLM só recebe e pode escolher candidatos financeiramente aprovados."""
        dados = {codigo: item for codigo, item in dados.items() if item[2] and item[2].status == "aprovado"}
        if not dados:
            return [], "deterministico"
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

        # Completa apenas com aprovações, sem preencher vagas com pendências/reprovações.
        for codigo in dados:
            if len(escolhidos) == 3:
                break
            if codigo not in {c for c, _ in escolhidos}:
                escolhidos.append((codigo, "Escolhido por regra: combina com os filtros e com o orçamento."))
        return escolhidos[:3], origem

    def _resposta_fase1(self, session_id, execution_id, pedido, sugestoes, dados, avaliacoes, clima,
                        registros, avisos, origem_llm, revisoes) -> PlanResponse:
        avisos = avisos_unicos(avisos + avisos_de_falha(registros))
        self.sessions.save(session_id, SessionState(
            pedido=pedido, sugestoes=sugestoes, candidatos=[c for c, _, _ in dados.values()],
            financeiro={codigo: f for codigo, (_, _, f) in dados.items() if f is not None}, clima=clima,
            execution_id=execution_id, transportes={codigo: t for codigo, (_, t, _) in dados.items()},
            avaliacoes_financeiras=avaliacoes, avisos=avisos))
        return PlanResponse(session_id=session_id, sugestoes=sugestoes, clima=clima, agentes=registros,
                            avisos=avisos, llm=origem_llm, execution_id=execution_id,
                            avaliacoes_financeiras=avaliacoes, revisoes_realizadas=revisoes)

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
        # O transporte pode ter mudado entre as fases. A alternativa também tem custos próprios.
        reavaliar = [candidato] + [c for c in estado.candidatos
                                  if c.codigo != candidato.codigo and (c.ambiente == "coberto" or c.tipo == "cinema")]
        execution_id = uuid.uuid4().hex
        dados_atuais, registros, avaliacoes = await self._avaliar(estado.pedido, reavaliar, execution_id, 0)
        por_codigo = {a.codigo: a for a in avaliacoes}
        _, transporte, financeiro = dados_atuais[candidato.codigo]
        if financeiro is None or financeiro.status != "aprovado":
            pendencias = ", ".join(financeiro.dados_faltantes) if financeiro else "avaliação indisponível"
            raise AssistantError(409, f"A opção deixou de ter aprovação financeira ({pendencias or financeiro.status}). "
                                 "Peça novas sugestões para consultar os custos atualizados.")
        sugestao = montar_sugestao(pedido.opcao, candidato, transporte, financeiro, sugestao.motivo,
                                   por_codigo[candidato.codigo].versao_proposta)
        plano_b = plano_chuva(candidato, dados_atuais, por_codigo)
        avisos = estado.avisos + avisos_de_falha(registros) + avisos_financeiros(avaliacoes)
        if sugestao.versao_proposta != estado.sugestoes[pedido.opcao - 1].versao_proposta:
            avisos.append("Os custos foram atualizados e reavaliados antes de montar o roteiro.")

        dados = {
            "passeio": resumo_candidato(candidato, transporte, financeiro),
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
            if roteiro_inclui_gasto_novo(roteiro.etapas, por_codigo[candidato.codigo].proposta):
                raise LLMError("O roteiro propôs alimentação ou extras fora da avaliação financeira.")
            etapas = sorted((ItineraryStep(**e.model_dump()) for e in roteiro.etapas), key=lambda e: e.horario)
            # A descrição do plano B é vinculada ao código e aos custos validados, nunca substituída pela LLM.
        except LLMError as exc:
            avisos.append(f"{exc} O roteiro foi montado por regra fixa.")
            etapas, origem = roteiro_deterministico(candidato, transporte), "deterministico"

        if estado.clima is not None and estado.clima.aviso:
            avisos.append(estado.clima.aviso)
        return Itinerary(
            session_id=pedido.session_id, opcao=pedido.opcao, passeio=sugestao, data=estado.pedido.data,
            participantes=estado.pedido.participantes, etapas=etapas, custos=financeiro,
            plano_b_chuva=plano_b, clima=estado.clima, avisos=avisos_unicos(avisos + self.llm.avisos), llm=origem,
            execution_id=execution_id, avaliacoes_financeiras=avaliacoes,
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


def resumo_candidato(c: EventCandidate, t: TransportEstimate | None, f: FinancialResponse | None) -> dict:
    """Só o necessário para a LLM, com a descrição encurtada."""
    return {
        "codigo": c.codigo, "nome": c.nome, "categoria": c.categoria, "regiao": c.regiao_administrativa,
        "ambiente": c.ambiente, "descricao": c.descricao[:300], "horarios": c.horarios,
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
        versao_proposta=versao, custos=f,
    )


def plano_chuva(escolhido: EventCandidate, dados: dict, avaliacoes: dict[str, FinancialAssessment]) -> RainPlan:
    for c, transporte, financeiro in sorted(dados.values(), key=lambda item: item[0].codigo != escolhido.codigo):
        if (c.ambiente == "coberto" or c.tipo == "cinema") and financeiro and financeiro.status == "aprovado":
            descricao = ("O passeio escolhido já é coberto; a chuva não deve atrapalhar a visita."
                         if c.codigo == escolhido.codigo else
                         f"Alternativa coberta: {c.nome} ({c.regiao_administrativa}), com avaliação financeira própria. "
                         "Confirme os horários da alternativa antes de substituir o passeio.")
            return RainPlan(codigo=c.codigo, nome=c.nome, descricao=descricao, transporte=transporte,
                            custos=financeiro, versao_proposta=avaliacoes[c.codigo].versao_proposta)
    return RainPlan(descricao="Nenhuma alternativa coberta com aprovação financeira; considere adiar o passeio.")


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
