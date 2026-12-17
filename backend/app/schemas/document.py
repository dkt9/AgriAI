from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


DocumentStatus = Literal["uploaded", "processing", "indexed", "failed"]


class DocumentOut(BaseModel):
    """Public representation of an ingested agricultural document."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    extension: str
    mime_type: str | None = None
    file_size_bytes: int
    content_hash: str
    title: str
    publisher: str | None = None
    publication_date: str | None = None
    source_url: str | None = None
    source_type: str
    verified_source: bool
    language: str
    crops: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    geographic_scope: str | None = None
    status: DocumentStatus
    failure_reason: str | None = None
    extraction_method: str | None = None
    ocr_used: bool = False
    page_count: int | None = None
    character_count: int | None = None
    chunk_count: int = 0
    embedding_model: str | None = None
    embedding_dimension: int | None = None
    created_at: datetime
    updated_at: datetime
    indexed_at: datetime | None = None


class DocumentUploadResponse(BaseModel):
    status: str
    message: str
    deduplicated: bool = False
    document: DocumentOut


class DocumentListResponse(BaseModel):
    items: list[DocumentOut]
    total: int


class DocumentChunkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    document_id: str
    chunk_index: int
    page_number: int | None = None
    section_title: str | None = None
    text: str
    character_count: int
    content_hash: str
    extraction_method: str
    ocr_used: bool
    language: str
    crops: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    created_at: datetime


class DocumentChunkListResponse(BaseModel):
    document_id: str
    items: list[DocumentChunkOut]
    total: int
