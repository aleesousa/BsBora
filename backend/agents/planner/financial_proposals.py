"""Montagem e identificação de propostas; o cálculo fica no Financeiro."""

import hashlib
import json
import re
import unicodedata

from ..contracts import EventCandidate, FinancialCost, FinancialRequest
from .schemas import PlanRequest, TransportEstimate


def texto_normalizado(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto.casefold())
                   if not unicodedata.combining(c))


# Só identifica gastos previstos; nenhum preço é extraído ou inferido do texto.
GASTOS = {
    "Almoço": ("alimentacao", r"\balmoc\w*\b"),
    "Jantar": ("alimentacao", r"\bjant\w*\b"),
    "Lanche": ("alimentacao", r"\blanch\w*\b"),
    "Café da manhã": ("alimentacao", r"\bcafe da manha\b"),
    "Alimentação": ("alimentacao", r"\b(?:refeic\w*|alimentacao|restaurante\w*|comer|comida\w*|bebida\w*|cafe(?! da manha))\b"),
    "Estacionamento": ("outros", r"\bestacionamento\b"),
    "Pedágio": ("outros", r"\bpedagio\b"),
    "Compras e lembranças": ("outros", r"\b(?:compras|souvenir\w*|lembrancinhas)\b"),
    "Aluguel de equipamento": ("outros", r"\b(?:aluguel|alugar)\b"),
}


def gastos_mencionados(texto: str) -> dict[str, str]:
    """Negação se aplica ao gasto da mesma oração, sem eliminar outros gastos."""
    resultado = {}
    for parte in re.split(r"[.;!?\n]|\bmas\b", texto_normalizado(texto)):
        for descricao, (categoria, padrao) in GASTOS.items():
            for match in re.finditer(padrao, parte):
                antes = parte[:match.start()]
                if re.search(r"\b(?:sem|dispenso|nao(?:\s+(?:quero|queremos|vamos|preciso|inclua|incluir|gastar)){0,3})"
                             r"\s+(?:(?:o|a|um|uma|de|com|para)\s+)*$", antes):
                    continue
                resultado[descricao] = categoria
    return resultado


def gasto_informado(descricao: str, categoria: str, custos: list[FinancialCost]) -> bool:
    if categoria == "alimentacao":
        alimentacao = [c for c in custos if c.categoria == categoria]
        if descricao == "Alimentação":
            return bool(alimentacao)
        # Uma refeição não cobre outra. O consumidor pode declarar um total explícito.
        if any(texto_normalizado(c.descricao) in {"alimentacao", "alimentacao total"} for c in alimentacao):
            return True
    padrao = GASTOS[descricao][1]
    return any(c.categoria == categoria and re.search(padrao, texto_normalizado(c.descricao)) for c in custos)


def preco_entrada(candidato: EventCandidate, *, ingresso_do_cartaz: bool = False) -> FinancialCost:
    """Tarifa confirmada para o perfil ou teto cadastrado; mínimo isolado não basta."""
    valor, tipo = None, None
    fonte = candidato.fonte_url[:1000] or None
    observacao = "Sem tarifa aplicável ou limite superior confirmado; o menor preço isolado não confirma o custo."
    if ingresso_do_cartaz:
        valor, tipo = candidato.preco_aplicavel_centavos, "estimado"
        fonte = "Cartaz enviado."
        observacao = "Valor anunciado no cartaz, sujeito a confirmação."
    elif candidato.preco_aplicavel_confirmado and candidato.preco_aplicavel_centavos is not None:
        valor, tipo = candidato.preco_aplicavel_centavos, "confirmado"
        observacao = "Tarifa confirmada por Eventos para o perfil e as condições deste pedido."
    elif candidato.preco_maximo_centavos is not None:
        minimo, maximo = candidato.preco_minimo_centavos, candidato.preco_maximo_centavos
        if minimo is None or minimo <= maximo:
            valor = maximo
            tipo = "confirmado" if minimo == maximo else "limite_conservador"
            observacao = "Preço único cadastrado." if minimo == maximo else "Maior preço cadastrado, usado como limite conservador."
    if candidato.regras_preco:
        observacao += f" Condições: {candidato.regras_preco}"
    return FinancialCost(
        descricao=f"Entrada: {candidato.nome}"[:300], categoria="entradas",
        valor_centavos=valor, incidencia=candidato.custo_base_tipo,
        tipo_valor=tipo, fonte=fonte, observacao=observacao[:1000],
    )


def custos_transporte(transporte: TransportEstimate | None) -> list[FinancialCost]:
    if transporte is not None and transporte.trechos is not None:
        custos = [FinancialCost(
            descricao=f"Transporte ({trecho.sentido.replace('_', ' ')})", categoria="transporte",
            **trecho.model_dump(exclude={"sentido"}),
        ) for trecho in transporte.trechos]
        sentidos = {t.sentido for t in transporte.trechos}
        if "ida_e_volta" in sentidos:
            return custos
        for sentido in ("ida", "volta"):
            if sentido not in sentidos:
                custos.append(FinancialCost(descricao=f"Transporte ({sentido})", categoria="transporte",
                                            incidencia="grupo"))
        return custos
    # Compatibilidade com o adaptador legado: o valor já inclui todas as pessoas/veículos.
    trecho = transporte.custo_trecho_centavos if transporte else None
    return [FinancialCost(
        descricao=descricao, categoria="transporte", valor_centavos=trecho, incidencia="grupo",
        tipo_valor="estimado" if trecho is not None else None,
        fonte="Estimativa de ida do Transporte; volta estimada igual à ida." if transporte else None,
    ) for descricao in ("Transporte (ida)", "Transporte (volta, estimada igual à ida)")]


def proposta_financeira(pedido: PlanRequest, candidato: EventCandidate,
                        transporte: TransportEstimate | None, *, ingresso_do_cartaz: bool = False) -> FinancialRequest:
    adicionais = [c.model_copy(deep=True) for c in pedido.gastos_adicionais]
    mencionados = gastos_mencionados(pedido.mensagem)
    if pedido.alimentacao_prevista:
        mencionados["Alimentação"] = "alimentacao"
    for descricao, categoria in mencionados.items():
        if not gasto_informado(descricao, categoria, adicionais):
            adicionais.append(FinancialCost(
                descricao=descricao, categoria=categoria, incidencia="por_pessoa" if categoria == "alimentacao" else None,
                fonte="Gasto previsto no pedido, ainda sem valor confirmado.",
            ))
    return FinancialRequest(
        participantes=pedido.participantes, orcamento_disponivel_centavos=pedido.orcamento_centavos,
        custos=[preco_entrada(candidato, ingresso_do_cartaz=ingresso_do_cartaz),
                *custos_transporte(transporte), *adicionais],
    )


def versao_proposta(pedido: PlanRequest, candidato: EventCandidate,
                     transporte: TransportEstimate | None, proposta: FinancialRequest) -> str:
    dados = {
        "pedido": pedido.model_dump(mode="json", exclude={"session_id"}),
        "candidato": candidato.model_dump(mode="json"),
        "transporte": transporte.model_dump(mode="json") if transporte else None,
        "proposta": proposta.model_dump(mode="json"),
    }
    return hashlib.sha256(json.dumps(dados, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def roteiro_inclui_gasto_novo(etapas, proposta: FinancialRequest) -> bool:
    """Uma LLM não pode acrescentar uma refeição ou extra fora da avaliação."""
    texto = " ".join(f"{e.atividade} {e.observacao or ''}" for e in etapas)
    for descricao, categoria in gastos_mencionados(texto).items():
        if not gasto_informado(descricao, categoria, proposta.custos or []):
            return True
    return False
