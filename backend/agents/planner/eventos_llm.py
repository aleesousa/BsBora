"""Seleção de eventos a partir das evidências recuperadas pelo backend."""

from typing import TYPE_CHECKING, Literal

from pydantic import Field

from ..contracts import AgentContract, EventCandidate, WeatherForecast
from ..events import clima_do_candidato
from .llm import LLMError, ClienteLLM

if TYPE_CHECKING:
    from .schemas import PlanRequest

CampoEvidencia = Literal[
    "descricao", "categoria", "regiao_administrativa", "ambiente", "horarios",
    "preco_maximo_centavos", "acessibilidade", "sessao_horario", "sessao_data",
    "cinema_nome", "adequado_criancas", "tipo",
]

INSTRUCOES = (
    "Você é o Agente de Eventos do BSBora, especialista em passeios, agenda cultural e cinema no DF. "
    "Selecione e ordene os candidatos que melhor atendem ao pedido do usuário, até o limite informado. "
    "Diretrizes obrigatórias: "
    "1. Cada opção DEVE conter seu código exato e um campo_evidencia existente no catálogo que fundamente a seleção. "
    "2. Para cinema ou eventos com data/horário, priorize sessões compatíveis com o pedido (sessao_horario, sessao_data, cinema_nome). "
    "3. Com chuva prevista, prefira locais cobertos (ambiente='coberto' ou tipo='cinema'). "
    "4. Em rodadas de revisão financeira, use a orientação como prioridade: "
    "   - Se 'reduzir_entrada': priorize opções gratuitas ou de menor preço (preco_maximo_centavos). "
    "   - Se 'reduzir_transporte': priorize opções na mesma região administrativa de partida do usuário ou próximas. "
    "   - Se 'completar_dados': evite opções com valores ausentes ou não confirmados. "
    "5. Preço ausente é desconhecido. Horário, acessibilidade e adequação a crianças exigem evidência comprovada. "
    "6. Exclua qualquer opção fora do catálogo ou já avaliada anteriormente. "
    "7. Se nenhuma opção for relevante ou atender às restrições obrigatórias, retorne lista vazia. "
    "Responda apenas no JSON pedido."
)


class SelecaoEvento(AgentContract):
    codigo: str
    campo_evidencia: CampoEvidencia


class SelecaoEventos(AgentContract):
    selecao: list[SelecaoEvento] = Field(max_length=20)


class EventoSelecionado(SelecaoEvento):
    evidencia: str | int | bool
    fonte_url: str


class AnaliseEventos(AgentContract):
    tentativa: int
    modelo: str
    selecao: list[EventoSelecionado]


class EventosLLM:
    def __init__(self, llm: ClienteLLM, modelo: str | None):
        self.llm = llm
        self.modelo = modelo

    async def selecionar(self, pedido: "PlanRequest", candidatos: list[EventCandidate],
                         clima: WeatherForecast | None, tentativa: int, limite: int,
                         revisao: dict | None) -> AnaliseEventos:
        modelo = self.llm.selecionar_modelo(self.modelo)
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
                **item.model_dump(), evidencia=evidencia, fonte_url=dados.get("fonte_url", ""),
            ))
        return AnaliseEventos(tentativa=tentativa, modelo=modelo, selecao=selecao)


def resumo_evento(c: EventCandidate) -> dict:
    dados = c.model_dump(mode="json", exclude_none=True, include={
        "codigo", "nome", "categoria", "regiao_administrativa", "fonte_url", "ambiente",
        "horarios", "acessibilidade", "adequado_criancas", "preco_maximo_centavos",
        "custo_base_tipo", "tipo", "sessao_horario", "sessao_data", "cinema_nome",
        "data_inicio", "data_fim",
    })
    dados["descricao"] = c.descricao[:240]
    return dados


def selecao_deterministica(candidatos: list[EventCandidate], pedido: "PlanRequest | None",
                           clima: WeatherForecast | None, limite: int,
                           revisao: dict | None = None, *,
                           clima_por_regiao: dict[str, WeatherForecast] | None = None) -> list[EventoSelecionado]:
    """Fallback determinístico quando a LLM de Eventos não puder ser consultada.

    Respeita as mesmas diretrizes:
    1. Revisão financeira:
       - 'reduzir_entrada': ordena por menores tarifas com evidência (preco_maximo_centavos).
       - 'reduzir_transporte': prioriza candidatos na mesma RA de partida do usuário.
    2. Clima: prioriza locais cobertos se houver previsão de chuva no destino do candidato.
    3. Para cada candidato, associa um campo de evidência real do catálogo.
    """
    if not candidatos:
        return []

    prioridade = (revisao or {}).get("prioridade")
    origem_usuario = (pedido.origem.lower().strip() if pedido and pedido.origem else "")

    def chove_no_destino(c: EventCandidate) -> bool:
        clima_cand = clima_do_candidato(c, clima, clima_por_regiao)
        return bool(clima_cand and (clima_cand.chove or clima_cand.chove_preventivo))

    def chave_ordenacao(c: EventCandidate) -> tuple:
        chove = chove_no_destino(c)
        coberto = 0 if not chove or c.ambiente == "coberto" or c.tipo == "cinema" else 1
        if prioridade == "reduzir_entrada":
            # Gratuitos e baratos primeiro; desconhecidos (None) por último
            preco = c.preco_maximo_centavos if c.preco_maximo_centavos is not None else 999_999_999
            return (preco, coberto)
        if prioridade == "reduzir_transporte" and origem_usuario:
            mesma_ra = 0 if c.regiao_administrativa and c.regiao_administrativa.lower().strip() == origem_usuario else 1
            return (mesma_ra, coberto)
        return (coberto,)

    ordenados = sorted(candidatos, key=chave_ordenacao)[:limite]
    selecionados: list[EventoSelecionado] = []

    for c in ordenados:
        chove = chove_no_destino(c)
        # Escolhe o campo de evidência mais representativo do contexto
        if prioridade == "reduzir_entrada" and c.preco_maximo_centavos is not None:
            campo: CampoEvidencia = "preco_maximo_centavos"
            valor = c.preco_maximo_centavos
        elif prioridade == "reduzir_transporte" and c.regiao_administrativa:
            campo = "regiao_administrativa"
            valor = c.regiao_administrativa
        elif chove and (c.ambiente == "coberto" or c.tipo == "cinema"):
            campo = "ambiente" if c.ambiente == "coberto" else "tipo"
            valor = c.ambiente if c.ambiente == "coberto" else c.tipo
        elif c.tipo == "cinema" and c.sessao_horario:
            campo = "sessao_horario"
            valor = c.sessao_horario.strftime("%H:%M")
        elif c.categoria:
            campo = "categoria"
            valor = c.categoria
        else:
            campo = "descricao"
            valor = c.descricao[:100]

        selecionados.append(EventoSelecionado(
            codigo=c.codigo,
            campo_evidencia=campo,
            evidencia=valor,
            fonte_url=c.fonte_url or "",
        ))

    return selecionados
