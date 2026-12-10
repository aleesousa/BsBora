"""Contratos pydantic do Agente Planejador.

Os contratos dos agentes de Eventos, Clima e Financeiro são reutilizados de
backend/agents/contracts.py. Aqui ficam apenas os modelos próprios do Planejador
e os do Transporte, que hoje devolve um dict sem contrato formal.
"""

from datetime import date, time
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ...contracts import CatalogTable, Period
from ...events_reconciler import DadosCartaz, ResultadoConciliacao
from ..contracts import (
    CostIncidence, CostValueType, EventCandidate, FinancialCost, FinancialRequest,
    FinancialResponse, PosterExtraction, WeatherForecast,
)
from .eventos_llm import AnaliseEventos
from .financeiro_llm import OrientacaoFinanceira
from .leitura_cartaz import AnaliseCartaz, CartazRecebido
from .observability import PlannerObservability

Centavos = Annotated[int, Field(ge=0, strict=True)]
MeioTransporte = Literal["onibus", "carro", "moto", "uber"]
NomeAgente = Literal["rag", "eventos", "clima", "transporte", "financeiro"]


class PlannerContract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# ---------------------------------------------------------------- Entrada do usuário

class PlanRequest(PlannerContract):
    """Pedido da fase 1: o que o usuário quer, quando, com quem e quanto pode gastar."""

    session_id: Annotated[str, Field(min_length=1, max_length=100)] | None = None
    mensagem: Annotated[str, Field(min_length=1, max_length=1000)]
    origem: Annotated[str, Field(max_length=200)] = Field(
        default="",
        description="Endereço ou Região Administrativa de partida (ex.: 'Taguatinga')."
    )
    coordenadas_origem: tuple[Annotated[float, Field(ge=-90, le=90, strict=True)],
                              Annotated[float, Field(ge=-180, le=180, strict=True)]] | None = Field(
        default=None, exclude=True, description="Latitude e longitude da origem, usadas para calcular o transporte."
    )
    data: date
    participantes: Annotated[int, Field(ge=1, le=50, strict=True)] = 1
    orcamento_centavos: Centavos
    meio_transporte: MeioTransporte = "onibus"
    categorias: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=10)
    criancas: bool | None = None
    acessibilidade: Annotated[str, Field(max_length=100)] | None = None
    regiao: Annotated[str, Field(max_length=100)] | None = None
    ambiente: Literal["aberto", "coberto"] | None = None
    periodos_ocupados: list[Period] = Field(default_factory=list, max_length=3)
    catalog_source: Literal["demo", "supabase"] | None = None
    catalog_table: CatalogTable = "passeios"
    catalog_tables: list[CatalogTable] | None = Field(default=None, min_length=1, max_length=3)
    alimentacao_prevista: bool = False
    gastos_adicionais: list[FinancialCost] = Field(default_factory=list, max_length=180)
    cartaz: DadosCartaz | None = None
    imagem_cartaz_base64: Annotated[str, Field(min_length=1, max_length=15_000_000)] | None = None

    @model_validator(mode="after")
    def validar_gastos_adicionais(self):
        if any(c.categoria in {"entradas", "transporte"} for c in self.gastos_adicionais):
            raise ValueError("Entradas e transporte são montados pelos agentes; informe apenas alimentação e outros gastos.")
        return self


class PedidoComCartaz(PlanRequest):
    """Pedido da rota com cartaz: a origem pode faltar e o Planejador pede depois."""

    origem: Annotated[str, Field(min_length=1, max_length=200)] | None = None

    @field_validator("origem", mode="before")
    @classmethod
    def origem_vazia_e_ausente(cls, valor):
        return None if isinstance(valor, str) and not valor.strip() else valor


class DetailRequest(PlannerContract):
    """Pedido da fase 2: qual das 3 opções o usuário escolheu."""

    session_id: Annotated[str, Field(min_length=1, max_length=100)]
    opcao: Annotated[int, Field(ge=1, le=3, strict=True)]


class JustificationRequest(PlannerContract):
    session_id: Annotated[str, Field(min_length=1, max_length=100)]
    execution_id: Annotated[str, Field(min_length=1, max_length=100)]


# ---------------------------------------------------------------- Respostas dos agentes

class TransportLeg(PlannerContract):
    sentido: Literal["ida", "volta", "ida_e_volta"]
    valor_centavos: Centavos | None = None
    incidencia: CostIncidence | None = "grupo"
    tipo_valor: CostValueType | None = "estimado"
    fonte: Annotated[str, Field(min_length=1, max_length=1000)] | None = None
    observacao: Annotated[str, Field(max_length=1000)] | None = None


class TransportEstimate(PlannerContract):
    """Custo legado de ida para o grupo, ou trechos explícitos com precedência."""

    meio: MeioTransporte
    distancia_km: float | None = None
    tempo_estimado_min: int | None = None
    custo_trecho_centavos: Centavos | None = None
    destino_origem: Literal["coordenadas", "texto"] | None = None
    trechos: list[TransportLeg] | None = Field(default=None, max_length=2)

    @model_validator(mode="after")
    def validar_trechos(self):
        sentidos = [t.sentido for t in self.trechos or []]
        if len(sentidos) != len(set(sentidos)) or ("ida_e_volta" in sentidos and len(sentidos) > 1):
            raise ValueError("Cada trecho de transporte deve ser contabilizado uma única vez.")
        return self


class FinancialAssessment(PlannerContract):
    """Correlação fora do contrato HTTP do Financeiro; uma versão por proposta."""

    execution_id: str
    codigo: str
    versao_proposta: str
    tentativa: int
    proposta: FinancialRequest
    resultado: FinancialResponse | None = None


class AgentStatus(PlannerContract):
    """Registro de cada chamada a um agente, devolvido ao usuário para transparência."""

    agente: NomeAgente
    situacao: Literal["ok", "falhou", "timeout"]
    fonte: Literal["real", "mock"]
    duracao_ms: int
    detalhe: str | None = None


# ---------------------------------------------------------------- Fase 1

class Suggestion(PlannerContract):
    opcao: Annotated[int, Field(ge=1, le=3)]
    codigo: str
    nome: str
    motivo: str
    regiao_administrativa: str
    ambiente: str | None = None
    preco_entrada_centavos: Centavos | None = None
    transporte: TransportEstimate | None = None
    custo_total_centavos: Centavos | None = None
    status_financeiro: Literal["aprovado", "revisao_necessaria", "dados_insuficientes", "nao_avaliado"]
    fonte_url: str
    sessao_data: date | None = None
    sessao_horario: time | None = None
    versao_proposta: str | None = None
    custos: FinancialResponse | None = None
    origem_preco: Literal["catalogo", "cartaz", "divergente", "desconhecido"] | None = None
    origem_horario: Literal["catalogo", "cartaz", "divergente", "desconhecido"] | None = None


class PlanResponse(PlannerContract):
    session_id: str
    sugestoes: list[Suggestion] = Field(max_length=3)
    clima: WeatherForecast | None = None
    agentes: list[AgentStatus]
    avisos: list[str] = Field(default_factory=list)
    llm: Literal["ollama", "deepseek", "fake", "deterministico"]
    execution_id: str | None = None
    avaliacoes_financeiras: list[FinancialAssessment] = Field(default_factory=list)
    revisoes_realizadas: int = 0
    analises_eventos: list[AnaliseEventos] = Field(default_factory=list)
    orientacoes_financeiras: list[OrientacaoFinanceira] = Field(default_factory=list)
    modelo_planejador: str | None = None
    observability: PlannerObservability | None = None
    justificativas_pendentes: bool = False
    # Presente só quando o pedido veio com a imagem de um cartaz.
    cartaz: CartazRecebido | None = None
    analise_cartaz: AnaliseCartaz | None = None
    conciliacao_cartaz: ResultadoConciliacao | None = None
    extracao_cartaz: PosterExtraction | None = None


class JustificationResponse(PlannerContract):
    execution_id: str
    motivos: dict[str, str]
    observability: PlannerObservability | None = None


# ---------------------------------------------------------------- Fase 2

class ItineraryStep(PlannerContract):
    horario: Annotated[str, Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")]
    atividade: str
    observacao: str | None = None


class RainPlan(PlannerContract):
    """Passeio coberto validado para o dia ou indicação de ausência de alternativa."""

    codigo: str | None = None
    nome: str | None = None
    descricao: str
    transporte: TransportEstimate | None = None
    custos: FinancialResponse | None = None
    versao_proposta: str | None = None
    clima: WeatherForecast | None = None


class Itinerary(PlannerContract):
    session_id: str
    opcao: int
    passeio: Suggestion
    data: date
    participantes: int
    etapas: list[ItineraryStep]
    custos: FinancialResponse | None = None
    plano_b_chuva: RainPlan
    clima: WeatherForecast | None = None
    avisos: list[str] = Field(default_factory=list)
    llm: Literal["ollama", "deepseek", "fake", "deterministico"]
    execution_id: str | None = None
    avaliacoes_financeiras: list[FinancialAssessment] = Field(default_factory=list)
    observability: PlannerObservability | None = None


# ---------------------------------------------------------------- Estado da sessão

class SessionState(BaseModel):
    """O que o Planejador guarda entre a fase 1 e a fase 2."""

    pedido: PlanRequest
    sugestoes: list[Suggestion]
    candidatos: list[EventCandidate]
    financeiro: dict[str, FinancialResponse] = Field(default_factory=dict)
    clima: WeatherForecast | None = None
    clima_por_regiao: dict[str, WeatherForecast] = Field(default_factory=dict)
    execution_id: str = ""
    transportes: dict[str, TransportEstimate | None] = Field(default_factory=dict)
    avaliacoes_financeiras: list[FinancialAssessment] = Field(default_factory=list)
    avisos: list[str] = Field(default_factory=list)
    conciliacao_cartaz: ResultadoConciliacao | None = None
