from dataclasses import dataclass, field
import math
import os
from pathlib import Path
import re
from urllib.parse import urlparse, urlsplit

from dotenv import load_dotenv

from .errors import AssistantError

ROOT = Path(__file__).resolve().parents[1]
CATALOG_TABLES = {"passeios", "passeios_catalogo", "sessoes_cinema", "eventos_sympla", "eventos_brasilia", "locais_osm"}


@dataclass(frozen=True)
class Settings:
    catalog_source: str = "supabase"
    supabase_url: str = ""
    supabase_publishable_key: str = ""
    catalog_table: str = "passeios"
    catalog_tables: tuple[str, ...] = ()
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:3b"
    ollama_timeout_seconds: int = 120
    ollama_num_ctx: int = 16384
    ollama_embedding_model: str = "embeddinggemma:300m"
    ollama_embedding_dimensions: int = 768
    ollama_embedding_timeout_seconds: int = 120
    retrieval_match_count: int = 3
    retrieval_min_similarity: float = 0.3
    event_ranking: str = "hybrid"
    auto_index_enabled: bool = True
    auto_index_interval_seconds: int = 30
    cors_allowed_origins: tuple[str, ...] = ("http://localhost:4173", "http://127.0.0.1:4173")
    rate_limit_ai_per_minute: int = 60
    chat_provider: str = "ollama"
    deepseek_model: str = "deepseek-flash"
    deepseek_api_key: str = field(default="", repr=False)
    embeddings_url: str = ""
    embeddings_api_token: str = field(default="", repr=False)

    @classmethod
    def from_env(cls):
        load_dotenv(ROOT / "backend" / ".env")
        auto_index = os.getenv("AUTO_INDEX_ENABLED", "true").strip().lower()
        if auto_index not in {"true", "false"}:
            raise ValueError("AUTO_INDEX_ENABLED deve ser true ou false.")
        settings = cls(
            catalog_source=os.getenv("CATALOG_SOURCE", "supabase"),
            supabase_url=os.getenv("SUPABASE_URL", "").rstrip("/"),
            supabase_publishable_key=os.getenv("SUPABASE_PUBLISHABLE_KEY", ""),
            catalog_table=os.getenv("SUPABASE_CATALOG_TABLE", "passeios"),
            catalog_tables=tuple(t.strip() for t in os.getenv("SUPABASE_CATALOG_TABLES", "").split(",") if t.strip()),
            ollama_url=os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/"),
            ollama_model=os.getenv("OLLAMA_MODEL", "qwen2.5:3b"),
            ollama_timeout_seconds=int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "120")),
            ollama_num_ctx=int(os.getenv("OLLAMA_NUM_CTX", "16384")),
            ollama_embedding_model=os.getenv("OLLAMA_EMBEDDING_MODEL", "embeddinggemma:300m"),
            ollama_embedding_dimensions=int(os.getenv("OLLAMA_EMBEDDING_DIMENSIONS", "768")),
            ollama_embedding_timeout_seconds=int(os.getenv("OLLAMA_EMBEDDING_TIMEOUT_SECONDS", "120")),
            retrieval_match_count=int(os.getenv("RETRIEVAL_MATCH_COUNT", "3")),
            retrieval_min_similarity=float(os.getenv("RETRIEVAL_MIN_SIMILARITY", "0.3")),
            event_ranking=os.getenv("EVENT_RANKING", cls.event_ranking).strip().lower(),
            auto_index_enabled=auto_index == "true",
            auto_index_interval_seconds=int(os.getenv("AUTO_INDEX_INTERVAL_SECONDS", "30")),
            cors_allowed_origins=tuple(
                o.strip() for o in os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:4173,http://127.0.0.1:4173").split(",") if o.strip()
            ),
            rate_limit_ai_per_minute=int(os.getenv("RATE_LIMIT_AI_PER_MINUTE", "60")),
            chat_provider=os.getenv("CHAT_PROVIDER", cls.chat_provider).strip().lower(),
            deepseek_model=os.getenv("DEEPSEEK_MODEL", cls.deepseek_model).strip(),
            deepseek_api_key=os.getenv("DEEPSEEK_API_KEY", "").strip(),
            embeddings_url=os.getenv("EMBEDDINGS_URL", "").strip(),
            embeddings_api_token=os.getenv("EMBEDDINGS_API_TOKEN", "").strip(),
        )
        settings.validate()
        return settings

    def validate(self):
        if self.catalog_source not in {"demo", "supabase"}:
            raise ValueError("CATALOG_SOURCE deve ser demo ou supabase.")
        if (self.catalog_table not in CATALOG_TABLES or not set(self.enabled_tables) <= CATALOG_TABLES
                or len(set(self.enabled_tables)) != len(self.enabled_tables)):
            raise ValueError(f"Configure tabelas únicas entre: {', '.join(sorted(CATALOG_TABLES))}.")
        if self.chat_provider not in {"ollama", "deepseek"}:
            raise ValueError("CHAT_PROVIDER deve ser ollama ou deepseek.")
        if self.chat_provider == "deepseek" and not (self.deepseek_model.strip() and self.deepseek_api_key.strip()):
            raise ValueError("Configure DEEPSEEK_MODEL e DEEPSEEK_API_KEY para CHAT_PROVIDER=deepseek.")
        # O endereço usado pelo chat Ollama fica restrito a loopback.
        url = urlparse(self.ollama_url)
        if (url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "::1"}
                or url.username or url.password or url.path not in {"", "/"} or url.query or url.fragment):
            raise ValueError("OLLAMA_URL deve apontar para um servidor HTTP local, sem caminho.")
        if not self.ollama_model.strip() or not 1 <= self.ollama_timeout_seconds <= 600:
            raise ValueError("Confira OLLAMA_MODEL e OLLAMA_TIMEOUT_SECONDS (1 a 600).")
        if not 4096 <= self.ollama_num_ctx <= 32768:
            raise ValueError("OLLAMA_NUM_CTX deve estar entre 4096 e 32768.")
        self.validate_embeddings_endpoint()
        if not self.ollama_embedding_model.strip():
            raise ValueError("OLLAMA_EMBEDDING_MODEL deve identificar um modelo de embeddings instalado.")
        if self.ollama_embedding_dimensions <= 0:
            raise ValueError("OLLAMA_EMBEDDING_DIMENSIONS deve ser maior que zero.")
        if not 1 <= self.ollama_embedding_timeout_seconds <= 600:
            raise ValueError("OLLAMA_EMBEDDING_TIMEOUT_SECONDS deve estar entre 1 e 600.")
        if not 1 <= self.retrieval_match_count <= 10:
            raise ValueError("RETRIEVAL_MATCH_COUNT deve estar entre 1 e 10.")
        if not math.isfinite(self.retrieval_min_similarity) or not -1 <= self.retrieval_min_similarity <= 1:
            raise ValueError("RETRIEVAL_MIN_SIMILARITY deve estar entre -1 e 1.")
        if self.event_ranking not in {"text", "hybrid"}:
            raise ValueError("EVENT_RANKING deve ser text ou hybrid.")
        if not 1 <= self.auto_index_interval_seconds <= 3600:
            raise ValueError("AUTO_INDEX_INTERVAL_SECONDS deve estar entre 1 e 3600.")

    @property
    def chat_model(self) -> str:
        return self.deepseek_model if self.chat_provider == "deepseek" else self.ollama_model

    def validate_embeddings_endpoint(self) -> None:
        if not self.embeddings_url:
            if self.embeddings_api_token:
                raise ValueError("Configure EMBEDDINGS_URL para usar EMBEDDINGS_API_TOKEN.")
            return

        url_error = "EMBEDDINGS_URL deve ser uma origem HTTPS, sem credenciais, caminho, consulta ou fragmento."
        if re.search(r"[\s\x00-\x1f\x7f\\?#]", self.embeddings_url):
            raise ValueError(url_error)
        try:
            url = urlsplit(self.embeddings_url)
            port = url.port
        except ValueError:
            raise ValueError(url_error) from None
        if (url.scheme != "https" or not url.hostname or url.username is not None
                or url.path not in {"", "/"} or port == 0):
            raise ValueError(url_error)
        if not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", self.embeddings_api_token):
            raise ValueError("Configure EMBEDDINGS_API_TOKEN com um token Bearer válido para EMBEDDINGS_URL.")

    @property
    def embeddings_base_url(self) -> str:
        return (self.embeddings_url or self.ollama_url).rstrip("/")

    @property
    def embeddings_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.embeddings_api_token}"} if self.embeddings_url else {}

    @property
    def enabled_tables(self):
        return self.catalog_tables or (self.catalog_table,)

    @property
    def vector_tables(self):
        return tuple(table for table in self.enabled_tables if table not in ("sessoes_cinema", "eventos_sympla", "eventos_brasilia"))

    def check_catalog(self, source: str, tables: list[str]) -> None:
        if source != self.catalog_source:
            raise AssistantError(409,
                "O site e a API estão usando catálogos diferentes. "
                f"O site usa {source}; a API usa {self.catalog_source}. "
                "Alinhe catalogSource em web/dist/config.mjs com CATALOG_SOURCE em backend/.env, "
                "reinicie a API e recarregue o site.")
        if source == "supabase" and (len(set(tables)) != len(tables) or set(tables) != set(self.enabled_tables)):
            raise AssistantError(409,
                "O site e a API estão usando catálogos diferentes. "
                f"Tabelas do site: {', '.join(tables)}. Tabelas da API: {', '.join(self.enabled_tables)}. "
                "Alinhe catalogTables e catalogEventTable em web/dist/config.mjs com SUPABASE_CATALOG_TABLES em backend/.env, "
                "reinicie a API e recarregue o site. O git pull não atualiza o backend/.env local.")

    @property
    def catalog_configured(self):
        url = urlparse(self.supabase_url)
        return self.catalog_source == "demo" or bool(
            url.scheme == "https" and url.hostname and not url.username and not url.password
            and url.path in {"", "/"} and not url.query and not url.fragment
            and re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]+", self.supabase_publishable_key)
        )
