"""Planejamento a partir do cartaz (Semana 5).

Com o cartaz, o passeio já está definido: não há descoberta por RAG/Eventos.
O Planejador confere o cartaz no catálogo (conciliação da frente de Eventos),
combina os campos com a pergunta (disponibilidade e orçamento), chama Transporte
para saber custo e tempo de deslocamento, escolhe a primeira sessão em que dá
para chegar a tempo e pede ao Financeiro o total e o saldo.
Tudo é determinístico: nenhum texto do cartaz é enviado a uma LLM.
"""

from datetime import date
from decimal import Decimal
import time as time_module
import uuid

from ...contracts import CinemaTour, today_local
from ...events_reconciler import DadosCartaz, ResultadoConciliacao, conciliar_evento_cartaz
from ...security import reject_injection
from ..contracts import EventCandidate, FinancialCost, FinancialResponse
from ..weather import resolve_ra
from .agents import avaliar_sessoes, coordenadas_do_catalogo, extrair_disponibilidade, hhmm, orcamento_efetivo
from .financial_proposals import proposta_financeira, versao_proposta
from .leitura_cartaz import AnaliseCartaz, CartazRecebido, LeituraCartaz, OrigemDado
from .orchestrator import Planner, montar_sugestao
from .schemas import AgentStatus, FinancialAssessment, PedidoComCartaz, PlanResponse, TransportEstimate


def reais(centavos: int) -> str:
    sinal = "-" if centavos < 0 else ""
    inteiro, fracao = divmod(abs(centavos), 100)
    return f"{sinal}R$ {inteiro:,}".replace(",", ".") + f",{fracao:02d}"


def dados_para_conciliar(leitura: LeituraCartaz) -> DadosCartaz:
    """Só o que foi lido com segurança vai para o catálogo; o resto o catálogo pode completar."""
    preco_lido = leitura.preco_status == "lido"
    return DadosCartaz(
        nome_evento=leitura.evento or "Evento não identificado no cartaz",
        data=leitura.data if leitura.data_status == "lido" else None,
        local=leitura.local,
        sessoes=list(leitura.sessoes) if leitura.sessoes_status == "lido" else [],
        preco_ingresso=Decimal(leitura.preco_centavos) / 100 if preco_lido else None,
        preco_cortado=not preco_lido,
        texto_bruto_ocr=leitura.texto_bruto or None,
    )


def preco_do_cartaz(leitura: LeituraCartaz, conciliacao: ResultadoConciliacao,
                    pendencias: list[str]) -> tuple[int | None, OrigemDado]:
    # Precedência igual à da rota JSON: o catálogo confirma ou completa o preço;
    # sem catálogo, vale o preço lido no cartaz. Divergência vira pendência à parte.
    if conciliacao.origem_preco == "catalogo" and conciliacao.preco_estimado is not None:
        return int(round(conciliacao.preco_estimado * 100)), "catalogo"
    if leitura.preco_status == "lido":
        return leitura.preco_centavos, "cartaz"
    if leitura.preco_status == "ambiguo":
        pendencias.append(f"Confirme o preço do ingresso: o cartaz parece indicar {reais(leitura.preco_centavos)}.")
    else:
        pendencias.append("Não consegui ler o preço do ingresso no cartaz. "
                          "Informe o valor ou envie uma imagem mais legível para calcular o total.")
    return None, "indisponivel"


def sessoes_do_cartaz(leitura: LeituraCartaz, conciliacao: ResultadoConciliacao):
    if leitura.sessoes_status == "lido":
        return leitura.sessoes, "catalogo" if conciliacao.origem_horario == "catalogo" else "cartaz"
    if conciliacao.origem_horario == "catalogo" and conciliacao.sessoes_disponiveis:
        return conciliacao.sessoes_disponiveis, "catalogo"
    return [], "indisponivel"


def candidato_do_cartaz(cartaz: CartazRecebido, preco: int | None, origem_preco: OrigemDado, dia: date,
                        conciliacao: ResultadoConciliacao) -> EventCandidate:
    leitura = cartaz.leitura
    evento = conciliacao.evento_catalogo
    # Local do catálogo só quando a conciliação não pediu para confirmar o local.
    local_catalogo = evento if evento is not None and "local" not in conciliacao.campos_para_confirmar else None
    nome = leitura.evento or (evento.nome if evento is not None else None) or "Evento do cartaz enviado"

    regiao = leitura.regiao_administrativa
    if local_catalogo is not None and local_catalogo.regiao_administrativa not in (None, "", "Não informada"):
        regiao = local_catalogo.regiao_administrativa
    elif regiao is None and leitura.local:
        _, nome_ra, _, usou_padrao = resolve_ra(leitura.local)
        regiao = None if usou_padrao else nome_ra
    endereco = (getattr(local_catalogo, "endereco", None) or getattr(local_catalogo, "local_nome", None)
                or leitura.endereco or leitura.local)
    fonte_url = (getattr(evento, "url_evento", None) or getattr(evento, "fonte_url", None)
                 if evento is not None else None) or f"cartaz:sha256:{cartaz.imagem.sha256}"
    return EventCandidate(
        codigo=f"cartaz-{cartaz.imagem.sha256[:12]}", nome=nome,
        descricao=(leitura.texto_bruto or nome)[:5000], categoria="evento",
        # Sem a Região Administrativa, o Transporte usa o endereço como destino.
        regiao_administrativa=regiao or "Não informada", endereco=endereco,
        # Com o local confirmado no catálogo, o Transporte vai até o evento, não até a RA.
        **coordenadas_do_catalogo(local_catalogo),
        cinema_nome=evento.cinema_nome if isinstance(evento, CinemaTour) else None,
        preco_minimo_centavos=preco, preco_maximo_centavos=preco,
        # /detalhar recalcula o ingresso a partir destes campos.
        preco_aplicavel_centavos=preco, preco_aplicavel_confirmado=origem_preco == "catalogo",
        fonte_url=str(fonte_url)[:1000], verificado_em=today_local(),
        tipo="cinema" if isinstance(evento, CinemaTour) else "evento", sessao_data=dia, fonte="cartaz",
    )


def custo_entrada(candidato: EventCandidate, preco: int | None, origem_preco: OrigemDado,
                  leitura: LeituraCartaz) -> FinancialCost:
    if origem_preco == "catalogo":
        fonte, tipo = "Catálogo do BsBora, conferido com o cartaz enviado.", "confirmado"
    else:
        origem = "leitura simulada" if leitura.fonte == "simulada" else "leitura do cartaz"
        fonte, tipo = f"Cartaz enviado ({origem}).", "estimado"
    return FinancialCost(
        descricao=f"Ingresso: {candidato.nome}"[:300], categoria="entradas", valor_centavos=preco,
        incidencia="por_pessoa", tipo_valor=tipo if preco is not None else None,
        fonte=fonte,
        observacao=None if preco is not None else "Preço não lido no cartaz nem encontrado no catálogo.",
    )


def subtotal(financeiro: FinancialResponse | None, categoria: str) -> int | None:
    if financeiro is None:
        return None
    itens = [c.subtotal_centavos for c in financeiro.custos_discriminados if c.categoria == categoria]
    return sum(itens) if itens and None not in itens else None


def resumo(analise: AnaliseCartaz, orcamento: int, *, tem_origem: bool = False) -> str:
    if analise.sessao_selecionada is None:
        return "Nenhuma sessão do cartaz pôde ser escolhida. Veja as pendências e a avaliação de cada sessão."
    sessao = f"Sessão das {hhmm(analise.sessao_selecionada)}"
    if analise.ingresso_centavos is None:
        return f"{sessao}: ainda não dá para calcular o total, porque falta o preço do ingresso."
    if analise.total_estimado_centavos is None:
        saldo = orcamento - analise.ingresso_centavos
        situacao = f"restam {reais(saldo)}" if saldo >= 0 else f"faltam {reais(-saldo)}"
        # Sem origem, falta um dado da pessoa; com origem, foi o Transporte que não respondeu.
        proximo_passo = ("Não consegui estimar o transporte agora. Tente de novo em instantes." if tem_origem
                         else "Informe a origem para estimar o transporte.")
        return (f"{sessao}: considerando só o ingresso ({reais(analise.ingresso_centavos)}), {situacao} "
                f"do orçamento de {reais(orcamento)}. {proximo_passo}")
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

    # 3. Conciliação com o catálogo (frente de Eventos): confirma, completa ou aponta divergências.
    dados_cartaz = dados_para_conciliar(leitura)
    inicio = time_module.perf_counter()
    conciliacao = conciliar_evento_cartaz(dados_cartaz, catalogo=await planner._catalogo_conciliacao(dia))
    registros.append(planner.registro_conciliacao(conciliacao, inicio))
    avisos.extend(planner.avisos_do_catalogo())
    if conciliacao.mensagem_status:
        avisos.append(conciliacao.mensagem_status)
    # Cada divergência fica visível com os dois valores; o bloqueio em /detalhar e na
    # interface vem do status "divergencia" guardado na sessão.
    pendencias += [f"{d.mensagem} Confirme na fonte antes de agendar." for d in conciliacao.divergencias]
    # O pedido guardado na sessão leva o cartaz para /detalhar reconferir a chegada à sessão.
    pedido_efetivo = pedido.model_copy(update={"orcamento_centavos": orcamento, "data": dia, "cartaz": dados_cartaz})

    # 4. Preço do ingresso.
    preco, origem_dados["preco"] = preco_do_cartaz(leitura, conciliacao, pendencias)
    candidato = candidato_do_cartaz(cartaz, preco, origem_dados["preco"], dia, conciliacao)

    # 5. Transporte: custo e tempo de deslocamento. Sem origem, não há como estimar.
    transporte: TransportEstimate | None = None
    tem_origem = planner.gateway.tem_origem_transporte(pedido)
    if not tem_origem:
        pendencias.append("Informe a origem do deslocamento para estimar o custo do transporte.")
    else:
        (transporte,), r = await planner.gateway.em_paralelo([planner.gateway.transporte(pedido_efetivo, candidato)])
        registros += r
    tempo = transporte.tempo_estimado_min if transporte else None

    # 6. Sessão: primeira em que dá para chegar a tempo.
    sessoes, origem_dados["sessoes"] = sessoes_do_cartaz(leitura, conciliacao)
    sessao, avaliadas = None, []
    if sessoes:
        sessao, avaliadas = avaliar_sessoes(sessoes, disponibilidade, tempo, dia)
        if sessao is None:
            pendencias.append("Nenhuma sessão do cartaz é compatível com a disponibilidade informada.")
    else:
        horarios = ", ".join(hhmm(s) for s in leitura.sessoes)
        pendencias.append(f"Confirme os horários das sessões: o cartaz parece indicar {horarios}." if horarios
                          else "Não consegui ler os horários das sessões. Informe o horário ou envie uma imagem mais legível.")
    candidato = candidato.model_copy(update={"sessao_horario": sessao})

    # 7. Financeiro: ingresso + transporte (+ gastos previstos no pedido) contra o orçamento.
    proposta = proposta_financeira(pedido_efetivo, candidato, transporte,
                                   ingresso_do_cartaz=origem_dados["preco"] == "cartaz")
    proposta.custos[0] = custo_entrada(candidato, preco, origem_dados["preco"], leitura)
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
    analise.resumo = resumo(analise, orcamento, tem_origem=tem_origem)

    sugestoes = []
    dados = {}
    if sessao is not None or not sessoes:
        sugestoes = [montar_sugestao(1, candidato, transporte, financeiro,
                                     "Evento do cartaz enviado, na sessão compatível com sua disponibilidade.", versao,
                                     origem_preco=conciliacao.origem_preco, origem_horario=conciliacao.origem_horario)]
        dados = {candidato.codigo: (candidato, transporte, financeiro)}
    resposta = planner._resposta_fase1(session_id, execution_id, pedido_efetivo, sugestoes, dados, avaliacoes,
                                       None, registros, avisos, "deterministico", 0, [], [],
                                       conciliacao_cartaz=conciliacao)
    resposta.cartaz = cartaz
    resposta.analise_cartaz = analise
    return resposta
