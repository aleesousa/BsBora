"""Seleção de eventos a partir das evidências recuperadas pelo backend."""

from typing import TYPE_CHECKING, Literal

from pydantic import Field

from ..contracts import AgentContract, EventCandidate, WeatherForecast
from .llm import LLMError, OllamaLLM

if TYPE_CHECKING:
    from .schemas import PlanRequest

CampoEvidencia = Literal[
    "descricao", "categoria", "regiao_administrativa", "ambiente", "horarios", "preco_maximo_centavos",
    "acessibilidade", "sessao_horario",
]

INSTRUCOES = (
    "Você é o Agente de Eventos do BSBora, especialista em passeios, agenda cultural e cinema no DF. "
    "Selecione e ordene os candidatos que atendem ao pedido, até o limite informado. Na revisão, use "
    "a orientação financeira como prioridade. Para reduzir transporte, use a região só como pista. "
    "Com chuva prevista, prefira locais cobertos quando compatíveis com o pedido. "
    "Para cada opção retorne seu código exato e um campo existente que fundamenta a seleção. "
    "Preço ausente é desconhecido. Horário, acessibilidade e adequação exigem evidência. "
    "Se nenhuma opção for relevante, retorne uma lista vazia. Responda apenas no JSON pedido."
)


class SelecaoEvento(AgentContract):
    codigo: str
    campo_evidencia: CampoEvidencia


class SelecaoEventos(AgentContract):
    selecao: list[SelecaoEvento] = Field(max_length=20)


class EventoSelecionado(SelecaoEvento):
    evidencia: str | int
    fonte_url: str


class AnaliseEventos(AgentContract):
    tentativa: int
    modelo: str
    selecao: list[EventoSelecionado]


class EventosLLM:
    def __init__(self, llm: OllamaLLM, modelo: str | None):
        self.llm = llm
        self.modelo = modelo

    async def selecionar(self, pedido: "PlanRequest", candidatos: list[EventCandidate],
                         clima: WeatherForecast | None, tentativa: int, limite: int,
                         revisao: dict | None) -> AnaliseEventos:
        modelo = self.modelo or self.llm.modelo
        evidencias = {c.codigo: resumo_evento(c) for c in candidatos}
        resposta = await self.llm.consultar(INSTRUCOES, {
            "pedido": pedido.model_dump(mode="json", exclude={"session_id", "gastos_adicionais"}),
            "clima": clima.model_dump(mode="json") if clima else None,
            "revisao_financeira": revisao, "limite": limite, "candidatos": list(evidencias.values()),
        }, SelecaoEventos, agente="eventos", tarefa="selecionar", modelo=modelo, num_predict=1024)

        vistos: set[str] = set()
        selecao = []
        if len(resposta.selecao) > limite:
            raise LLMError("Eventos ultrapassou o limite de candidatos.")
        for item in resposta.selecao:
            dados = evidencias.get(item.codigo, {})
            evidencia = dados.get(item.campo_evidencia)
            if item.codigo in vistos or evidencia is None or evidencia == "":
                raise LLMError("Eventos devolveu código repetido ou seleção sem evidência no catálogo.")
            vistos.add(item.codigo)
            selecao.append(EventoSelecionado(
                **item.model_dump(), evidencia=evidencia, fonte_url=dados["fonte_url"],
            ))
        return AnaliseEventos(tentativa=tentativa, modelo=modelo, selecao=selecao)


def resumo_evento(c: EventCandidate) -> dict:
    dados = c.model_dump(mode="json", exclude_none=True, include={
        "codigo", "nome", "categoria", "regiao_administrativa", "fonte_url", "ambiente",
        "horarios", "acessibilidade", "adequado_criancas", "preco_maximo_centavos",
        "custo_base_tipo", "tipo", "sessao_horario", "sessao_data", "data_inicio", "data_fim",
    })
    dados["descricao"] = c.descricao[:240]
    return dados
