"""A LLM financeira orienta a revisão de propostas calculadas em centavos."""

import re
from typing import TYPE_CHECKING, Literal

from ..contracts import AgentContract, FinancialResponse
from .llm import LLMError, ClienteLLM

if TYPE_CHECKING:
    from .schemas import FinancialAssessment, PlanRequest

Prioridade = Literal[
    "reduzir_entrada", "reduzir_transporte", "menor_custo_total", "completar_dados", "priorizar_aprovada",
]

INSTRUCOES = (
    "Você é o Agente Financeiro do BSBora. Oriente a próxima decisão do Planejador com base "
    "nas avaliações em centavos. Escolha um código e uma prioridade da lista desse mesmo código. "
    "Para revisão, use reducao_minima_centavos como a economia necessária para manter o grupo e o teto. "
    "Compare esse valor aos totais de entradas e transporte para escolher onde buscar economia primeiro. "
    "Se nenhum desses totais atingir a redução mínima, prefira menor_custo_total. "
    "Para dados insuficientes, considere a descrição, a categoria e o campo ausente em dados_faltantes. "
    "Escolha o código da proposta com a pendência mais relevante e use completar_dados. "
    "Entre aprovadas, considere folga e a quantidade de valores estimados. "
    "Use apenas os resultados recebidos e devolva somente o JSON pedido."
)


class DecisaoFinanceira(AgentContract):
    codigo: str
    prioridade: Prioridade


class OrientacaoFinanceira(DecisaoFinanceira):
    tentativa: int
    modelo: str


class FinanceiroLLM:
    def __init__(self, llm: ClienteLLM, modelo: str | None):
        self.llm = llm
        self.modelo = modelo

    async def orientar(self, pedido: "PlanRequest", avaliacoes: list["FinancialAssessment"],
                      tentativa: int, buscar_alternativa: bool) -> OrientacaoFinanceira | None:
        opcoes = [resumo_avaliacao(a.codigo, a.resultado) for a in avaliacoes if a.resultado is not None]
        ordem = ("revisao_necessaria", "aprovado", "dados_insuficientes") if buscar_alternativa else (
            "aprovado", "dados_insuficientes", "revisao_necessaria",
        )
        for status in ordem:
            elegiveis = {o["codigo"]: o for o in opcoes if o["status"] == status}
            if elegiveis:
                break
        else:
            return None

        modelo = self.llm.selecionar_modelo(self.modelo)
        decisao = await self.llm.consultar(INSTRUCOES, {
            "participantes": pedido.participantes, "orcamento_centavos": pedido.orcamento_centavos,
            "avaliacoes": list(elegiveis.values()),
        }, DecisaoFinanceira, agente="financeiro", tarefa="orientar", modelo=modelo, num_predict=128)
        if decisao.prioridade not in elegiveis.get(decisao.codigo, {}).get("prioridades_permitidas", []):
            raise LLMError("Financeiro devolveu uma orientação incompatível com a avaliação.")
        return OrientacaoFinanceira(**decisao.model_dump(), tentativa=tentativa, modelo=modelo)


def resumo_avaliacao(codigo: str, f: FinancialResponse) -> dict:
    prioridades: list[Prioridade]
    if f.status == "aprovado":
        prioridades = ["priorizar_aprovada"]
    elif f.status == "dados_insuficientes":
        prioridades = ["completar_dados"]
    else:
        prioridades = ["menor_custo_total"]
        if f.totais_por_categoria_centavos.get("entradas"):
            prioridades.append("reduzir_entrada")
        if f.totais_por_categoria_centavos.get("transporte"):
            prioridades.append("reduzir_transporte")
    return {
        "codigo": codigo, "status": f.status, "prioridades_permitidas": prioridades,
        "total_centavos": f.total_centavos, "saldo_restante_centavos": f.saldo_restante_centavos,
        "reducao_minima_centavos": f.restricoes_nova_proposta.reducao_minima_centavos,
        "totais_por_categoria_centavos": f.totais_por_categoria_centavos,
        "dados_faltantes": [resumo_pendencia(caminho, f) for caminho in f.dados_faltantes[:10]],
        "itens_estimados": sum(c.tipo_valor == "estimado" for c in f.custos_discriminados),
    }


def resumo_pendencia(caminho: str, f: FinancialResponse) -> dict[str, str]:
    correspondencia = re.fullmatch(r"custos\[([0-9]+)\]\.(\w+)", caminho)
    if correspondencia is None:
        return {"campo": caminho}

    indice = int(correspondencia[1])
    if indice >= len(f.custos_discriminados):
        return {"campo": caminho}

    custo = f.custos_discriminados[indice]
    return {
        "caminho": caminho, "descricao": custo.descricao, "categoria": custo.categoria,
        "campo": correspondencia[2],
    }
