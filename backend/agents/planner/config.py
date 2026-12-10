"""Configuração do Agente Planejador (Orquestrador).

Lê as variáveis PLANNER_* do mesmo backend/.env usado pelo restante da API.
Os dados do Ollama (URL e modelo) vêm do Settings do backend, para não duplicar.
"""

from dataclasses import dataclass, field
import os

import httpx
from dotenv import load_dotenv

from ...config import ROOT
from ..transport import NOMINATIM_URL

# Nomes dos agentes consultados pelo Planejador. "rag" e "clima" são tratados como
# agentes separados, embora hoje sejam ferramentas (retrieval.search e weather.py).
AGENTES = ("rag", "eventos", "clima", "transporte", "financeiro")
MEIOS_TRANSPORTE = ("onibus", "carro", "moto", "uber")


@dataclass(frozen=True)
class PlannerSettings:
    # mock: todos os agentes usam respostas fixas; real: chama os agentes do backend.
    agents_mode: str = "mock"
    # Lista de agentes que continuam em mock mesmo com agents_mode=real.
    mock_agents: frozenset[str] = field(default_factory=frozenset)
    agent_timeout_seconds: float = 10.0
    # ollama: geração estrita no provedor configurado; fake: JSON fixo; auto: permite fallback.
    llm_mode: str = "auto"
    transport_concurrency: int = 3
    nominatim_url: str = NOMINATIM_URL
    max_candidates: int = 6
    max_revision_rounds: int = 2
    events_model: str | None = None
    financial_model: str | None = None

    @classmethod
    def from_env(cls, *, default_agents_mode: str = "mock") -> "PlannerSettings":
        load_dotenv(ROOT / "backend" / ".env")
        mocks = os.getenv("PLANNER_MOCK_AGENTS", "")
        settings = cls(
            agents_mode=os.getenv("PLANNER_AGENTS_MODE", default_agents_mode).strip().lower(),
            mock_agents=frozenset(a.strip().lower() for a in mocks.split(",") if a.strip()),
            agent_timeout_seconds=float(os.getenv("PLANNER_AGENT_TIMEOUT_SECONDS", "10")),
            llm_mode=os.getenv("PLANNER_LLM_MODE", "auto").strip().lower(),
            transport_concurrency=int(os.getenv("PLANNER_TRANSPORT_CONCURRENCY", "3")),
            nominatim_url=os.getenv("PLANNER_NOMINATIM_URL", NOMINATIM_URL).strip(),
            max_candidates=int(os.getenv("PLANNER_MAX_CANDIDATES", "6")),
            max_revision_rounds=int(os.getenv("PLANNER_MAX_REVISION_ROUNDS", "2")),
            events_model=os.getenv("PLANNER_EVENTS_MODEL", "").strip() or None,
            financial_model=os.getenv("PLANNER_FINANCIAL_MODEL", "").strip() or None,
        )
        settings.validate()
        return settings

    def validate(self) -> None:
        if self.agents_mode not in {"mock", "real"}:
            raise ValueError("PLANNER_AGENTS_MODE deve ser mock ou real.")
        if not self.mock_agents <= set(AGENTES):
            raise ValueError(f"PLANNER_MOCK_AGENTS aceita apenas: {', '.join(AGENTES)}.")
        if not 0 < self.agent_timeout_seconds <= 120:
            raise ValueError("PLANNER_AGENT_TIMEOUT_SECONDS deve estar entre 0 e 120.")
        if self.llm_mode not in {"ollama", "fake", "auto"}:
            raise ValueError("PLANNER_LLM_MODE deve ser ollama, fake ou auto.")
        if not 1 <= self.transport_concurrency <= 10:
            raise ValueError("PLANNER_TRANSPORT_CONCURRENCY deve estar entre 1 e 10.")
        geocodificador = httpx.URL(self.nominatim_url)
        if geocodificador.scheme not in {"http", "https"} or not geocodificador.host:
            raise ValueError("PLANNER_NOMINATIM_URL deve ser uma URL HTTP ou HTTPS absoluta.")
        if not 3 <= self.max_candidates <= 20:
            raise ValueError("PLANNER_MAX_CANDIDATES deve estar entre 3 e 20.")
        if not 0 <= self.max_revision_rounds <= 2:
            raise ValueError("PLANNER_MAX_REVISION_ROUNDS deve estar entre 0 e 2.")

    def usa_mock(self, agente: str) -> bool:
        """Indica se o agente deve ser atendido pelo mock."""
        return self.agents_mode == "mock" or agente in self.mock_agents
