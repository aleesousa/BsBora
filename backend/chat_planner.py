"""Adapta pedidos de roteiro do chat ao Planejador com avaliação financeira."""

from datetime import date
import re

from .agents.contracts import WeatherForecast
from .agents.planner.orchestrator import Planner
from .agents.planner.schemas import DetailRequest, PlanRequest
from .agents.weather import resolve_ra
from .calendar_queries import is_calendar_only
from .contracts import ChatRequest, ChatResponse
from .errors import AssistantError
from .intent import extrair_criterios, pede_parque_com_previsao, pede_previsao
from .planning import asks_to_schedule, normalized


def pede_planejamento_no_chat(mensagem: str) -> bool:
    texto = normalized(mensagem)
    if re.search(r"^\s*(?:como|qual|quais|quanto|quando|onde|o que|nao)\b|"
                 r"\b(?:quero|gostaria de)\s+saber\b|\bnao\s+(?:quero|preciso|monte|planeje)\b", texto):
        return False
    if asks_to_schedule(texto):
        return True
    return bool(re.search(
        r"\b(?:planej(?:e|ar)|organiz(?:e|ar)|mont(?:e|ar)|cri(?:e|ar)|prepar(?:e|ar))\b"
        r"[^.!?]*\b(?:roteiros?|passeios?|role|dia|semana|agenda|programacao|orcamento)\b"
        r"|\b(?:quero|queria|gostaria de|preciso de|sugira|indique|fac[ao]|fazer)\s+"
        r"(?:(?:um|o|meu)\s+)?roteiro\b",
        texto,
    ))


def pede_roteiro(mensagem: str) -> bool:
    texto = normalized(mensagem)
    if re.search(r"^\s*(?:como|qual|quais|quanto|quando|onde|nao)\b", texto):
        return False
    if re.search(r"\bnao\s+(?:quero|preciso|monte|planeje)\b|\b(?:quero|gostaria de)\s+(?:saber|consultar|entender)\b", texto):
        return False
    if pede_parque_com_previsao(texto):
        return True
    return bool(re.search(
        r"\b(?:planej(?:e|ar|a)|organiz(?:e|ar)|mont(?:e|ar)|cri(?:e|ar)|prepar(?:e|ar)|"
        r"fac[ao]|faz(?:er)?|quer[oi]|queria|gostaria|preciso|sugir[ae]|sugerir)\b[^.!?]*\b(?:roteiro|passeio|role)\b",
        texto,
    ) and ("roteiro" in texto or re.search(r"\b(?:planej\w+|organiz\w+|mont\w+|custos?)\b", texto)))


def preparar_roteiro(request: ChatRequest, datas: list[date], hoje: date) -> PlanRequest | ChatResponse | None:
    mensagem = request.message
    if not pede_roteiro(mensagem):
        anterior = next((m.content for m in reversed(request.history) if m.role == "user"), "")
        if not (datas and is_calendar_only(mensagem) and pede_roteiro(anterior)
                and not re.search(r"\b(?:qual|quais|quando|como|cai|que dia)\b", normalized(mensagem))):
            return None
        mensagem = anterior

    contexto = request.context
    if not datas:
        if re.search(r"\b(?:dia\s+\d|\d{1,2}/\d|\d{4}-\d{2}-\d{2})", normalized(mensagem)):
            return ChatResponse(message="Qual é a data do passeio? Informe um dia válido para eu montar o roteiro.",
                                catalog_source=request.catalog_source)
        datas = sorted(dia for dia in contexto.free_dates if dia >= hoje)[:1]
    dados = {"catalog_source": request.catalog_source, "calendar_dates": datas}
    if not datas:
        return ChatResponse(message="Para qual dia você quer o roteiro?", **dados)
    if len(datas) != 1:
        return ChatResponse(message="Qual dessas datas você quer usar para montar o roteiro?", **dados)
    dia = datas[0]
    if dia < hoje:
        return ChatResponse(message="Escolha uma data de hoje em diante para o roteiro.", **dados)
    mes = dia.strftime("%Y-%m")
    if mes != contexto.month:
        return ChatResponse(message="Vou consultar o saldo do mês solicitado.", required_context_month=mes, **dados)
    ocupados = sorted({slot.period for slot in contexto.occupied_slots if slot.date == dia})
    if len(ocupados) == 3:
        return ChatResponse(message="Todos os períodos desse dia estão ocupados. Qual outra data você prefere?", **dados)

    criterios = extrair_criterios(mensagem)
    orcamento = contexto.available_centavos
    if criterios.preco_maximo_centavos is not None:
        orcamento = min(orcamento, criterios.preco_maximo_centavos)
    return PlanRequest(mensagem=mensagem, origem=contexto.origin, data=dia, participantes=contexto.participants,
                       orcamento_centavos=orcamento, meio_transporte=request.transport, periodos_ocupados=ocupados,
                       criancas=True if contexto.children or "criancas" in criterios.publico else None)


def valor(centavos: int | None) -> str:
    if centavos is None:
        return "a confirmar"
    reais, fracao = divmod(centavos, 100)
    return f"R$ {reais:,}".replace(",", ".") + f",{fracao:02d}"


def resumo_previsao(clima: WeatherForecast | None, regiao: str, dia: date, *, simulada: bool,
                    solicitada: bool) -> str | None:
    chave_destino, nome_destino, _, destino_aproximado = resolve_ra(regiao)
    if clima is not None:
        chave_previsao, _, _, previsao_aproximada = resolve_ra(clima.regiao)
        if (destino_aproximado or previsao_aproximada or clima.localizacao_aproximada
                or chave_previsao != chave_destino or clima.data != dia):
            clima = None
    if not solicitada and (clima is None or not clima.chove):
        return None
    titulo = "Previsão simulada de chuva" if simulada else "Previsão de chuva"
    if clima is None:
        return f"**{titulo}:** previsão indisponível para o local do passeio."
    turno = {"manha": " de manhã", "tarde": " à tarde", "noite": " à noite"}.get(clima.turno_avaliado, "")
    cabecalho = f"**{titulo} em {nome_destino} para {dia:%d/%m/%Y}{turno}:**"
    if clima.status != "disponivel":
        return f"{cabecalho} previsão indisponível para a data."
    if clima.probabilidade_chuva is not None:
        resumo = f"probabilidade máxima de chuva de {clima.probabilidade_chuva}%"
    elif clima.chove:
        resumo = "há indicação de chuva, com probabilidade não informada"
    else:
        resumo = "probabilidade de chuva não informada"
    fonte = "" if simulada else f" · Fonte: {clima.fonte}"
    return f"{cabecalho} {resumo}{fonte}."


async def montar_roteiro(planner: Planner, pedido: PlanRequest, request: ChatRequest) -> ChatResponse:
    plano = await planner.planejar(pedido)
    avisos = list(plano.avisos)
    simulacao = (request.catalog_source == "demo" or any(agente.fonte == "mock" for agente in plano.agentes)
                 or plano.llm == "fake")
    partes = []
    detalhado = False
    clima = plano.clima
    clima_simulado = any(agente.agente == "clima" and agente.fonte == "mock" for agente in plano.agentes)
    sugestao = next(iter(plano.sugestoes), None)
    if sugestao is not None:
        try:
            roteiro = await planner.detalhar(DetailRequest(session_id=plano.session_id, opcao=sugestao.opcao))
        except AssistantError as erro:
            if erro.status != 409:
                raise
            partes.append(erro.message)
        else:
            detalhado = bool(roteiro.etapas)
            clima = roteiro.clima or clima
            simulacao = simulacao or roteiro.llm == "fake"
            avisos.extend(roteiro.avisos)
            titulo = "Seu roteiro sugerido" if detalhado else "Passeio avaliado"
            partes.append(f"{titulo} para {pedido.data:%d/%m/%Y}\n"
                          f"{roteiro.passeio.nome} · {roteiro.passeio.regiao_administrativa}\n"
                          f"Total previsto do grupo: {valor(roteiro.passeio.custo_total_centavos)}\n"
                          f"Fonte: {roteiro.passeio.fonte_url}")
            if detalhado:
                partes.append("\n".join(f"{etapa.horario} · {etapa.atividade}"
                                        + (f" ({etapa.observacao})" if etapa.observacao else "") for etapa in roteiro.etapas))
            partes.append(f"Se chover: {roteiro.plano_b_chuva.descricao}")
        if outras := plano.sugestoes[1:]:
            partes.append("Outras opções avaliadas\n" + "\n".join(
                f"{sugestao.nome} · {valor(sugestao.custo_total_centavos)} para o grupo" for sugestao in outras
            ))
    elif plano.avaliacoes_financeiras:
        partes.append(f"Nenhuma opção para {pedido.data:%d/%m/%Y} recebeu aprovação financeira. "
                      "Você pode ajustar a data ou o orçamento do passeio.")
    else:
        partes.append(f"Nenhuma opção confirmada para os critérios do pedido em {pedido.data:%d/%m/%Y}.")
    if sugestao is not None:
        previsao = resumo_previsao(clima, sugestao.regiao_administrativa, pedido.data, simulada=clima_simulado,
                                   solicitada=pede_previsao(pedido.mensagem))
        if previsao:
            partes.insert(1, previsao)
    if simulacao:
        avisos.insert(0, "Demonstração: este planejamento contém dados ou respostas simuladas.")
    return ChatResponse(message="\n\n".join(partes), warnings=list(dict.fromkeys(avisos)),
                        catalog_source=request.catalog_source, planner_itinerary=detalhado)
