"""Cliente Ollama compartilhado e instruções do agente Planejador.

Segue o mesmo padrão de backend/assistant.py: Ollama local via /api/chat, com
'format' = JSON Schema do pydantic e temperatura 0. A URL e o modelo vêm do
Settings do backend (OLLAMA_URL e OLLAMA_MODEL).

Modos (PLANNER_LLM_MODE):
- ollama: usa o Ollama; se falhar, levanta LLMError.
- fake:   devolve JSON fixo, sem rede, para testar o fluxo sem Ollama.
- auto:   tenta o Ollama e, se ele não responder, usa o fake e avisa.
"""

import json
from typing import Literal, TypeVar

import httpx
from pydantic import BaseModel, Field, ValidationError

from ...config import Settings
from .config import PlannerSettings
from .observability import medir

Tarefa = Literal["sugestoes", "orientar_sem_sugestoes", "roteiro"]
M = TypeVar("M", bound=BaseModel)


class LLMError(Exception):
    pass


# ---------------------------------------------------------------- Formatos que a LLM deve devolver

class SugestaoLLM(BaseModel):
    codigo: str = Field(description="Código exato de um dos candidatos recebidos.")
    motivo: str = Field(description="Uma ou duas frases explicando por que combina com o pedido.")


class SugestoesLLM(BaseModel):
    sugestoes: list[SugestaoLLM] = Field(min_length=1, max_length=3)


class ProximoPassoLLM(BaseModel):
    acao: str = Field(description="Uma chave de acoes_disponiveis.")


MARCOS_ROTEIRO = ("saida", "chegada", "fim_visita", "chegada_origem")


class EtapaLLM(BaseModel):
    tipo: Literal["saida", "chegada", "atividade", "fim_visita", "chegada_origem"]
    horario: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    atividade: str
    observacao: str | None = None


class RoteiroLLM(BaseModel):
    etapas: list[EtapaLLM] = Field(min_length=4, max_length=12)


INSTRUCOES = {
    "orientar_sem_sugestoes": (
        "Você é o Agente Planejador do BSBora. A busca terminou sem passeios aprovados. "
        "Escolha em acoes_disponiveis o próximo passo mais útil para o pedido. "
        "Devolva a chave da ação no JSON solicitado."
    ),
    "sugestoes": (
        "Você é o Agente Planejador do BSBora, que sugere passeios no Distrito Federal. "
        "Escolha até 3 candidatos diferentes da lista recebida, todos aprovados pelo financeiro, "
        "considerando o clima previsto e o pedido do usuário. Use apenas códigos da lista. "
        "Use as evidências de Eventos para fundamentar a escolha e a prioridade do Financeiro como desempate. "
        "Não invente preços, horários nem locais. Responda em português, somente no JSON pedido."
    ),
    "roteiro": (
        "Você é o Agente Planejador do BSBora. Monte um roteiro de um dia para o passeio escolhido, "
        "com horários HH:MM. Inclua exatamente uma etapa de cada tipo nesta ordem: saida (da origem), "
        "chegada (ao passeio), fim_visita (saída do passeio) e chegada_origem (após a volta). "
        "Etapas opcionais de tipo atividade devem ocorrer estritamente entre chegada e fim_visita. "
        "Use o roteiro de referência ou ajuste os horários respeitando o funcionamento cadastrado, "
        "a duração estimada da visita e o tempo de deslocamento informado em cada sentido. "
        "As etapas de ida ou volta podem ter o mesmo horário nas duas pontas se o deslocamento for de zero minutos. "
        "Inclua refeições ou extras somente quando já estiverem na composição de custos aprovada. "
        "Quando estiverem ausentes dos custos, omita qualquer menção a refeições ou extras nas etapas. "
        "Use apenas o tempo de transporte, os custos e o clima recebidos; não invente valores. "
        "Responda em português, somente no JSON pedido."
    ),
}


class PlannerLLM:
    def __init__(self, planner: PlannerSettings, client: httpx.AsyncClient | None = None,
                 settings: Settings | None = None):
        self.planner = planner
        self.ollama = OllamaLLM(client, settings)
        self.avisos: list[str] = []

    async def gerar(self, tarefa: Tarefa, dados: dict, formato: type[M]) -> tuple[M, str]:
        """Devolve (resposta validada, origem), onde origem é 'ollama' ou 'fake'."""
        with medir("planner_geracao", agente="planejador", tarefa=tarefa):
            if self.planner.llm_mode != "fake":
                try:
                    return await self._ollama(tarefa, dados, formato), "ollama"
                except LLMError:
                    if self.planner.llm_mode == "ollama":
                        raise
                    self.avisos.append("O Ollama não respondeu; o Planejador usou respostas fixas (modo fake).")
            return formato.model_validate(fake(tarefa, dados)), "fake"

    async def _ollama(self, tarefa: Tarefa, dados: dict, formato: type[M]) -> M:
        return await self.ollama.consultar(INSTRUCOES[tarefa], dados, formato, agente="planejador", tarefa=tarefa)


class OllamaLLM:
    def __init__(self, client: httpx.AsyncClient | None, settings: Settings | None):
        self.client = client
        self._settings = settings

    @property
    def settings(self) -> Settings:
        if self._settings is None:
            self._settings = Settings.from_env()
        return self._settings

    @property
    def modelo(self) -> str:
        return self.settings.ollama_model

    async def consultar(self, instrucoes: str, dados: dict, formato: type[M], *,
                        agente: str, tarefa: str,
                        modelo: str | None = None, num_predict: int = 2048) -> M:
        settings = self.settings
        modelo = modelo or settings.ollama_model
        mensagens = [
            {"role": "system", "content": instrucoes},
            # Os dados vão como JSON no papel de usuário, separados das instruções.
            {"role": "user", "content": json.dumps(dados, ensure_ascii=False, default=str)},
        ]
        corpo = {"model": modelo, "messages": mensagens, "stream": False,
                 "format": schema_ollama(formato), "think": False,
                 "options": {"temperature": 0, "num_ctx": settings.ollama_num_ctx, "num_predict": num_predict}}
        try:
            with medir("planner_ollama", agente=agente, tarefa=tarefa, modelo=modelo):
                if self.client is None:
                    async with httpx.AsyncClient(trust_env=False) as client:
                        resposta = await client.post(f"{settings.ollama_url}/api/chat", json=corpo,
                                                    timeout=settings.ollama_timeout_seconds)
                else:
                    resposta = await self.client.post(f"{settings.ollama_url}/api/chat", json=corpo,
                                                      timeout=settings.ollama_timeout_seconds)
                resposta.raise_for_status()
                return formato.model_validate_json(resposta.json()["message"]["content"])
        except (httpx.HTTPError, KeyError, TypeError, ValueError, ValidationError) as exc:
            raise LLMError(f"Falha ao consultar o Ollama ({type(exc).__name__}).") from exc


def schema_ollama(formato: type[BaseModel]) -> dict:
    """JSON Schema sem as restrições que a gramática do Ollama não aceita.

    'pattern', por exemplo, faz o Ollama responder 400 ("failed to parse grammar").
    As restrições removidas continuam valendo na validação pydantic da resposta.
    Mesmo critério de ollama_schema() em backend/assistant.py.
    """
    removidas = {"title", "pattern", "format", "minLength", "maxLength", "minItems", "maxItems"}

    def simplificar(valor):
        if isinstance(valor, dict):
            return {k: simplificar(v) for k, v in valor.items() if k not in removidas}
        if isinstance(valor, list):
            return [simplificar(v) for v in valor]
        return valor

    return simplificar(formato.model_json_schema())


def fake(tarefa: Tarefa, dados: dict) -> dict:
    """JSON fixo no formato que a LLM deveria devolver.

    Para as sugestões, usa os 3 primeiros códigos recebidos, porque códigos
    inventados seriam rejeitados pela validação do orquestrador.
    """
    if tarefa == "orientar_sem_sugestoes":
        return {"acao": next(iter(dados["acoes_disponiveis"]))}
    if tarefa == "sugestoes":
        return {"sugestoes": [
            {"codigo": c["codigo"], "motivo": "Sugestão do modo fake: combina com o pedido e cabe no orçamento."}
            for c in dados.get("candidatos", [])[:3]
        ]}
    etapas = list(dados["roteiro_referencia"])
    custos = (dados.get("passeio", {}).get("custos") or {}).get("custos_discriminados", [])
    if etapas[1]["horario"] < "12:00" < etapas[2]["horario"] and any(c["categoria"] == "alimentacao" for c in custos):
        etapas.insert(2, {"tipo": "atividade", "horario": "12:00", "atividade": "Alimentação prevista na proposta"})
    return {
        "etapas": etapas,
    }
