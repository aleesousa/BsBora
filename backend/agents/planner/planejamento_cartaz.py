"""Planejamento a partir do cartaz (Semana 5).

Com o cartaz, o passeio já está definido: não há descoberta por RAG/Eventos.
O Planejador combina os campos lidos com a pergunta (disponibilidade e orçamento),
chama Transporte para saber custo e tempo de deslocamento, escolhe a primeira
sessão em que dá para chegar a tempo e pede ao Financeiro o total e o saldo.
Tudo é determinístico: nenhum texto do cartaz é enviado a uma LLM.
"""

from datetime import date, datetime, time, timedelta
import uuid

from ...contracts import today_local
from ...security import reject_injection
from ..contracts import EventCandidate, FinancialCost, FinancialResponse
from .agents import Disponibilidade, extrair_disponibilidade, orcamento_efetivo
from .financial_proposals import proposta_financeira, versao_proposta
from .leitura_cartaz import AnaliseCartaz, CartazRecebido, LeituraCartaz, SessaoAvaliada
from .orchestrator import Planner, montar_sugestao
from .schemas import AgentStatus, FinancialAssessment, PedidoComCartaz, PlanResponse, TransportEstimate

# Folga entre a chegada estimada e o início da sessão (fila, entrada, assento).
MARGEM_CHEGADA_MIN = 10


def reais(centavos: int) -> str:
    sinal = "-" if centavos < 0 else ""
    inteiro, fracao = divmod(abs(centavos), 100)
    return f"{sinal}R$ {inteiro:,}".replace(",", ".") + f",{fracao:02d}"


def hhmm(horario: time) -> str:
    return f"{horario:%H:%M}".replace(":00", "h") if horario.minute == 0 else f"{horario:%Hh%M}"


def avaliar_sessoes(sessoes: list[time], disponibilidade: Disponibilidade, tempo_min: int | None,
                    dia: date) -> tuple[time | None, list[SessaoAvaliada]]:
    """Marca cada sessão como compatível ou não; a escolhida é a primeira compatível."""
    avaliadas: list[SessaoAvaliada] = []
    sair, voltar = disponibilidade.sair_apos, disponibilidade.voltar_ate
    for sessao in sorted(sessoes):
        motivo, compativel = "Compatível com a disponibilidade informada.", True
        if sair is not None and sessao <= sair:
            motivo, compativel = f"Começa antes de você poder sair ({hhmm(sair)}).", False
        elif voltar is not None and sessao >= voltar:
            motivo, compativel = f"Começa depois do horário em que você precisa voltar ({hhmm(voltar)}).", False
        elif sair is not None and tempo_min is not None:
            chegada = (datetime.combine(dia, sair) + timedelta(minutes=tempo_min)).time()
            limite = (datetime.combine(dia, sessao) - timedelta(minutes=MARGEM_CHEGADA_MIN)).time()
            if chegada > limite:
                motivo, compativel = (f"Saindo às {hhmm(sair)}, a chegada estimada é {hhmm(chegada)}: "
                                      f"não sobram {MARGEM_CHEGADA_MIN} minutos antes da sessão."), False
            else:
                motivo = f"Saindo às {hhmm(sair)}, a chegada estimada é {hhmm(chegada)}."
        elif sair is not None:
            folga = (datetime.combine(dia, sair) + timedelta(minutes=MARGEM_CHEGADA_MIN)).time()
            if sessao < folga:
                motivo, compativel = f"Começa logo depois do horário de saída ({hhmm(sair)}).", False
            else:
                motivo = "Começa depois do horário de saída; o tempo de deslocamento não foi estimado."
        avaliadas.append(SessaoAvaliada(horario=sessao, compativel=compativel, motivo=motivo))
    escolhida = next((s.horario for s in avaliadas if s.compativel), None)
    return escolhida, avaliadas


def preco_do_cartaz(leitura: LeituraCartaz, pendencias: list[str]) -> int | None:
    # Ponto de integração com Eventos e catálogo: quando houver conferência no catálogo,
    # a regra de precedência (cartaz × catálogo) entra aqui.
    if leitura.preco_status == "lido":
        return leitura.preco_centavos
    if leitura.preco_status == "ambiguo":
        pendencias.append(f"Confirme o preço do ingresso: o cartaz parece indicar {reais(leitura.preco_centavos)}.")
    else:
        pendencias.append("Não consegui ler o preço do ingresso no cartaz. "
                          "Informe o valor ou envie uma imagem mais legível para calcular o total.")
    return None


def candidato_do_cartaz(cartaz: CartazRecebido, preco: int | None, dia: date) -> EventCandidate:
    leitura = cartaz.leitura
    nome = leitura.evento or "Evento do cartaz enviado"
    return EventCandidate(
        codigo=f"cartaz-{cartaz.imagem.sha256[:12]}", nome=nome,
        descricao=(leitura.texto_bruto or nome)[:5000], categoria="evento",
        # Sem a Região Administrativa, o Transporte usa o endereço como destino.
        regiao_administrativa="Não informada", endereco=leitura.local,
        preco_minimo_centavos=preco, preco_maximo_centavos=preco,
        fonte_url=f"cartaz:sha256:{cartaz.imagem.sha256}", verificado_em=today_local(),
        tipo="evento", sessao_data=dia, fonte="cartaz",
    )


def custo_entrada(candidato: EventCandidate, preco: int | None, leitura: LeituraCartaz) -> FinancialCost:
    origem = "leitura simulada" if leitura.fonte == "simulada" else "leitura do cartaz"
    return FinancialCost(
        descricao=f"Ingresso: {candidato.nome}"[:300], categoria="entradas", valor_centavos=preco,
        incidencia="por_pessoa", tipo_valor="confirmado" if preco is not None else None,
        fonte=f"Cartaz enviado ({origem}).",
        observacao=None if preco is not None else "Preço não lido no cartaz.",
    )


def subtotal(financeiro: FinancialResponse | None, categoria: str) -> int | None:
    if financeiro is None:
        return None
    itens = [c.subtotal_centavos for c in financeiro.custos_discriminados if c.categoria == categoria]
    return sum(itens) if itens and None not in itens else None


def resumo(analise: AnaliseCartaz, orcamento: int) -> str:
    if analise.sessao_selecionada is None:
        return "Nenhuma sessão do cartaz pôde ser escolhida. Veja as pendências e a avaliação de cada sessão."
    sessao = f"Sessão das {hhmm(analise.sessao_selecionada)}"
    if analise.ingresso_centavos is None:
        return f"{sessao}: ainda não dá para calcular o total, porque falta o preço do ingresso."
    if analise.total_estimado_centavos is None:
        saldo = orcamento - analise.ingresso_centavos
        situacao = f"restam {reais(saldo)}" if saldo >= 0 else f"faltam {reais(-saldo)}"
        return (f"{sessao}: considerando só o ingresso ({reais(analise.ingresso_centavos)}), {situacao} "
                f"do orçamento de {reais(orcamento)}. Informe a origem para estimar o transporte.")
    partes = f"ingresso {reais(analise.ingresso_centavos)}"
    if analise.transporte_centavos is not None:
        partes += f" + transporte estimado {reais(analise.transporte_centavos)}"
    saldo = analise.saldo_centavos
    situacao = (f"Sobram {reais(saldo)}" if saldo > 0 else "Cabe exatamente" if saldo == 0
                else f"Faltam {reais(-saldo)}")
    return (f"{sessao}: total estimado de {reais(analise.total_estimado_centavos)} ({partes}). "
            f"{situacao} do orçamento de {reais(orcamento)}.")


async def planejar_com_cartaz(planner: Planner, pedido: PedidoComCartaz, cartaz: CartazRecebido) -> PlanResponse:
    reject_injection(pedido.model_dump(mode="json"), source="request")
    leitura = cartaz.leitura
    session_id = pedido.session_id or planner.sessions.new_id()
    execution_id = uuid.uuid4().hex
    registros: list[AgentStatus] = []
    avisos: list[str] = []
    pendencias: list[str] = []
    origem_dados: dict = {"evento": "cartaz" if leitura.evento else "indisponivel",
                          "local": "cartaz" if leitura.local else "indisponivel"}

    # 1. Pergunta: disponibilidade e orçamento.
    disponibilidade = extrair_disponibilidade(pedido.mensagem)
    orcamento = orcamento_efetivo(pedido)
    if disponibilidade.sair_apos is None:
        avisos.append("A pergunta não informa a partir de que horas você pode sair; "
                      "considerei todas as sessões do cartaz.")

    # 2. Data: a do cartaz vale quando está legível; divergência vira pendência.
    dia = pedido.data
    origem_dados["data"] = "pedido"
    if leitura.data_status == "lido" and leitura.data is not None:
        dia, origem_dados["data"] = leitura.data, "cartaz"
        if leitura.data != pedido.data:
            pendencias.append(f"O cartaz indica {leitura.data:%d/%m/%Y}, mas o pedido foi para "
                              f"{pedido.data:%d/%m/%Y}. Confirme a data; usei a do cartaz.")
    pedido_efetivo = pedido.model_copy(update={"orcamento_centavos": orcamento, "data": dia})

    # 3. Preço do ingresso.
    preco = preco_do_cartaz(leitura, pendencias)
    origem_dados["preco"] = "cartaz" if preco is not None else "indisponivel"
    candidato = candidato_do_cartaz(cartaz, preco, dia)

    # 4. Transporte: custo e tempo de deslocamento. Sem origem, não há como estimar.
    transporte: TransportEstimate | None = None
    if pedido.origem is None:
        pendencias.append("Informe a origem do deslocamento para estimar o custo do transporte.")
    else:
        (transporte,), r = await planner.gateway.em_paralelo([planner.gateway.transporte(pedido_efetivo, candidato)])
        registros += r
    tempo = transporte.tempo_estimado_min if transporte else None

    # 5. Sessão: primeira em que dá para chegar a tempo.
    sessao, avaliadas = None, []
    if leitura.sessoes_status == "lido":
        sessao, avaliadas = avaliar_sessoes(leitura.sessoes, disponibilidade, tempo, dia)
        origem_dados["sessoes"] = "cartaz"
        if sessao is None:
            pendencias.append("Nenhuma sessão do cartaz é compatível com a disponibilidade informada.")
    else:
        origem_dados["sessoes"] = "indisponivel"
        horarios = ", ".join(hhmm(s) for s in leitura.sessoes)
        pendencias.append(f"Confirme os horários das sessões: o cartaz parece indicar {horarios}." if horarios
                          else "Não consegui ler os horários das sessões. Informe o horário ou envie uma imagem mais legível.")
    candidato = candidato.model_copy(update={"sessao_horario": sessao})

    # 6. Financeiro: ingresso + transporte (+ gastos previstos no pedido) contra o orçamento.
    proposta = proposta_financeira(pedido_efetivo, candidato, transporte)
    proposta.custos[0] = custo_entrada(candidato, preco, leitura)
    (financeiro,), r = await planner.gateway.em_paralelo([planner.gateway.financeiro(proposta)])
    registros += r
    versao = versao_proposta(pedido_efetivo, candidato, transporte, proposta)
    avaliacoes = [FinancialAssessment(execution_id=execution_id, codigo=candidato.codigo, versao_proposta=versao,
                                      tentativa=0, proposta=proposta, resultado=financeiro)]

    transporte_centavos = subtotal(financeiro, "transporte")
    origem_dados["transporte"] = "estimativa" if transporte_centavos is not None else "indisponivel"
    total = financeiro.total_centavos if financeiro else None
    analise = AnaliseCartaz(
        sair_apos=disponibilidade.sair_apos, voltar_ate=disponibilidade.voltar_ate,
        tempo_deslocamento_min=tempo, orcamento_considerado_centavos=orcamento,
        sessao_selecionada=sessao, sessoes_avaliadas=avaliadas,
        ingresso_centavos=subtotal(financeiro, "entradas") if preco is not None else None,
        transporte_centavos=transporte_centavos,
        total_estimado_centavos=total, saldo_centavos=orcamento - total if total is not None else None,
        origem_dados=origem_dados, pendencias=pendencias, resumo="",
    )
    analise.resumo = resumo(analise, orcamento)

    sugestoes = []
    dados = {}
    if sessao is not None or leitura.sessoes_status != "lido":
        sugestoes = [montar_sugestao(1, candidato, transporte, financeiro,
                                     "Evento do cartaz enviado, na sessão compatível com sua disponibilidade.", versao)]
        dados = {candidato.codigo: (candidato, transporte, financeiro)}
    resposta = planner._resposta_fase1(session_id, execution_id, pedido_efetivo, sugestoes, dados, avaliacoes,
                                       None, registros, avisos, "deterministico", 0, [], [])
    resposta.cartaz = cartaz
    resposta.analise_cartaz = analise
    return resposta
