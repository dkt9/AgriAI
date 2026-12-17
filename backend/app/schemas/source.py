from pydantic import BaseModel, Field


class SourceReference(BaseModel):
    """Verified citation mapped directly to a retrieved document chunk."""

    citation_id: str | None = None
    document_id: str
    chunk_id: str
    title: str
    publisher: str | None = None
    publication_date: str | None = None
    page: int | None = None
    section: str | None = None
    excerpt: str
    source_url: str | None = None
    source_type: str = "user_upload_unverified"
    verified_source: bool = False
    extraction_method: str
    ocr_used: bool = False
    language: str = "unknown"
    crops: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    geographic_scope: str | None = None
    score: float | None = None
    retrieval_methods: list[str] = Field(default_factory=list)
