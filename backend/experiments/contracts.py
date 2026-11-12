"""Contratos de dados e schemas para experimentos comparativos de RAG."""

from datetime import datetime
from typing import Annotated, Any, Literal
from zoneinfo import ZoneInfo
from pydantic import BaseModel, ConfigDict, Field


def experiment_timestamp() -> str:
    """Timestamp padronizado com timezone America/Sao_Paulo."""
    return datetime.now(ZoneInfo("America/Sao_Paulo")).isoformat()


QuestionType = Literal[
    "fatos_locais",
    "restricoes_combinadas",
    "informacao_ausente",
    "local_fora_catalogo",
]

QuestionGroup = Literal["ajuste", "avaliacao_final"]


class GroundTruth(BaseModel):
    """Gabarito e expectativas verificáveis de uma pergunta."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    expected_answer: Annotated[str, Field(min_length=1)]
    expected_behavior: Literal[
        "responder_com_fatos",
        "reconhecer_incerteza",
        "abster_ausencia",
        "recusar_fora_dominio",
    ]
    expected_tours: list[str] = Field(default_factory=list)
    expected_sources: list[str] = Field(default_factory=list)
    critical_facts: dict[str, str | None] = Field(default_factory=dict)
    notes: str | None = None


class QuestionItem(BaseModel):
    """Pergunta do experimento com metadados e gabarito."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: Annotated[str, Field(pattern=r"^(AJU|FIN)-\d{2}$")]
    group: QuestionGroup
    type: QuestionType
    question: Annotated[str, Field(min_length=3, max_length=1000)]
    ground_truth: GroundTruth


class RetrievalMatchEvidence(BaseModel):
    """Evidência de um documento recuperado fornecido ou não ao modelo."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    codigo: str
    title: str
    document_id: str
    similarity: float | None = None
    catalog_table: str
    fonte_url: str | None = None
    supplied_text: str = ""


class RetrievalTrace(BaseModel):
    """Rastreabilidade da etapa de recuperação vetorial."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    query: str
    effective_query: str
    status: str
    model: str
    model_digest: str
    elapsed_ms: float
    match_count: int
    min_similarity: float
    matches: list[RetrievalMatchEvidence] = Field(default_factory=list)
    hit_at_k: bool | None = None


class ModeResult(BaseModel):
    """Resultado da execução de um dos modos (Sem RAG ou Com RAG)."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    mode: Literal["sem_rag", "com_rag"]
    prompt_messages: list[dict[str, Any]] = Field(default_factory=list)
    response_text: str = ""
    raw_response_text: str | None = None
    grounding: dict[str, Any] | None = None
    model_elapsed_ms: float | None = None
    total_elapsed_ms: float = 0.0
    status: Literal["ok", "abstained", "error"] = "ok"
    error_message: str | None = None
    retrieval: RetrievalTrace | None = None


class ComparisonRecord(BaseModel):
    """Registro pareado de execução de uma pergunta nos dois modos."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    record_id: str
    question_id: str
    question: QuestionItem
    mode_a_no_rag: ModeResult
    mode_b_rag: ModeResult
    executed_at: str
    diff_summary: dict[str, Any] = Field(default_factory=dict)


class ExperimentReport(BaseModel):
    """Relatório consolidado de uma rodada experimental."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    experiment_id: str
    created_at: str
    configuration: dict[str, Any]
    summary: dict[str, Any]
    records: list[ComparisonRecord]

