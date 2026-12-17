from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.source import SourceReference


class SearchFilters(BaseModel):
    crop: list[str] = Field(default_factory=list)
    topic: list[str] = Field(default_factory=list)
    language: str | None = None
    document_ids: list[str] = Field(default_factory=list)
    source_type: str | None = None
    verified_only: bool = False
    geographic_scope: str | None = None


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    filters: SearchFilters | None = None
    use_reranker: bool = True

    @field_validator("query")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Query must not be empty.")
        return cleaned


class SearchHitOut(BaseModel):
    chunk_id: str
    document_id: str
    title: str
    publisher: str | None = None
    page_number: int | None = None
    section_title: str | None = None
    text: str
    language: str
    crops: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    source_type: str
    verified_source: bool
    extraction_method: str
    ocr_used: bool
    semantic_score: float | None = None
    keyword_score: float | None = None
    fusion_score: float = 0.0
    rerank_score: float | None = None
    final_score: float = 0.0
    retrieval_methods: list[str] = Field(default_factory=list)


class SearchResponse(BaseModel):
    query: str
    normalized_query: str
    detected_language: str
    total_hits: int
    semantic_available: bool
    reranker_used: str
    hits: list[SearchHitOut]


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=3000)
    conversation_id: str | None = None
    language: Literal["auto", "en", "ar"] = "auto"
    filters: SearchFilters | None = None

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question must not be empty.")
        return cleaned


class ChatResponse(BaseModel):
    conversation_id: str
    message_id: str
    answer: str
    language: str
    insufficient_evidence: bool = False
    generation_mode: str
    sources: list[SourceReference] = Field(default_factory=list)
    clarifying_questions: list[str] = Field(default_factory=list)
    safety_notice: str | None = None
    retrieval_diagnostics: dict[str, Any] | None = None


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    conversation_id: str
    role: Literal["user", "assistant"]
    content: str
    insufficient_evidence: bool = False
    generation_mode: str | None = None
    sources: list[SourceReference] = Field(default_factory=list)
    clarifying_questions: list[str] = Field(default_factory=list)
    retrieval_diagnostics: dict[str, Any] | None = None
    created_at: datetime


class ConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    language: str
    message_count: int = 0
    created_at: datetime
    updated_at: datetime


class ConversationDetail(BaseModel):
    id: str
    title: str
    language: str
    created_at: datetime
    updated_at: datetime
    messages: list[MessageOut] = Field(default_factory=list)


class ConversationListResponse(BaseModel):
    items: list[ConversationSummary]
    total: int


class FeedbackRequest(BaseModel):
    message_id: str
    helpful: bool
    comment: str | None = Field(default=None, max_length=1000)


class FeedbackResponse(BaseModel):
    id: str
    message_id: str
    conversation_id: str
    helpful: bool
    comment: str | None = None
    created_at: datetime
