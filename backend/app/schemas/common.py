from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    application: str
    service: str = "AgriAI"
    version: str = "1.0.0"


class DependencyStatus(BaseModel):
    status: Literal["connected", "configured", "ready", "fallback", "unavailable", "unconfigured"]
    detail: str | None = None


class ReadinessResponse(BaseModel):
    status: Literal["healthy", "degraded", "unhealthy"]
    postgresql: DependencyStatus
    qdrant: DependencyStatus
    embeddings: DependencyStatus
    llm: DependencyStatus


class MetadataConfigResponse(BaseModel):
    app_name: str
    supported_extensions: list[str]
    max_upload_size_mb: int
    source_types: list[dict[str, str]]
    categories: list[str]
    embedding_provider: str
    embedding_model: str
    reranker_provider: str
    llm_provider: str
    llm_model: str | None = None
    admin_auth_required: bool = False


class DeleteResponse(BaseModel):
    status: str
    id: str
    message: str
