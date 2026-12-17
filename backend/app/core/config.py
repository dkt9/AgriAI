
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application configuration loaded from environment variables and .env."""

    APP_NAME: str = "AgriAI"
    APP_ENV: str = "development"
    API_PREFIX: str = "/api"

    DATABASE_URL: str
    QDRANT_URL: str
    QDRANT_API_KEY: str | None = None
    QDRANT_COLLECTION: str = "agriai_chunks"

    UPLOAD_DIR: str = "data/uploads"
    MAX_UPLOAD_SIZE_MB: int = 100
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Chunking defaults (configurable; evaluate on real agricultural corpora)
    CHUNK_SIZE_CHARS: int = 900
    CHUNK_OVERLAP_CHARS: int = 150

    # Configurable embedding provider: fastembed | ollama | openai_compatible | gemini
    EMBEDDING_PROVIDER: str = "fastembed"
    EMBEDDING_MODEL: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    EMBEDDING_VECTOR_SIZE: int = 384
    EMBEDDING_BASE_URL: str = "http://localhost:11434"
    EMBEDDING_API_KEY: str | None = None
    EMBEDDING_BATCH_SIZE: int = 32
    EMBEDDING_TIMEOUT_SECONDS: float = 60.0

    # Configurable reranker provider: lexical | fastembed | none
    RERANKER_PROVIDER: str = "lexical"
    RERANKER_MODEL: str = "Xenova/ms-marco-MiniLM-L-6-v2"

    # Configurable LLM provider: extractive | ollama | openai_compatible | gemini
    LLM_PROVIDER: str = "extractive"
    LLM_MODEL: str = ""
    LLM_BASE_URL: str = "http://localhost:11434"
    LLM_API_KEY: str | None = None
    LLM_TEMPERATURE: float = 0.1
    LLM_TIMEOUT_SECONDS: float = 60.0

    # Retrieval & RAG safeguards
    RETRIEVAL_TOP_K: int = 12
    RETRIEVAL_FINAL_K: int = 5
    MAX_CONTEXT_CHARS: int = 7500
    MIN_EVIDENCE_SCORE: float = 0.22

    # Optional admin key for protecting document management endpoints in shared deployments
    ADMIN_API_KEY: str | None = None

    model_config = SettingsConfigDict(
        env_file=BACKEND_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def upload_path(self) -> Path:
        path = Path(self.UPLOAD_DIR)
        if not path.is_absolute():
            path = BACKEND_ROOT / path
        return path

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024


settings = Settings()

