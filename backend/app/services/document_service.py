from datetime import datetime, timezone
from pathlib import Path
import uuid

from fastapi import BackgroundTasks
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.core.security import compute_sha256, validate_upload_file
from app.db.postgres import SessionLocal
from app.models.document import Document, DocumentChunk
from app.services.chunking_service import chunk_document_segments
from app.services.document_parser import parse_document_structured
from app.services.embedding_service import embedding_service
from app.services.vector_store import vector_store


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_tag_list(raw_values: list[str] | str | None) -> list[str]:
    if raw_values is None:
        return []
    if isinstance(raw_values, str):
        parts = [item.strip().lower() for item in raw_values.split(",")]
        return sorted({p for p in parts if p})
    return sorted({str(item).strip().lower() for item in raw_values if str(item).strip()})


def save_uploaded_document(
    db: Session,
    *,
    filename: str,
    content_type: str | None,
    content: bytes,
    title: str | None = None,
    publisher: str | None = None,
    publication_date: str | None = None,
    source_url: str | None = None,
    source_type: str = "user_upload_unverified",
    verified_source: bool = False,
    language: str = "unknown",
    crops: list[str] | str | None = None,
    topics: list[str] | str | None = None,
    geographic_scope: str | None = None,
) -> tuple[Document, bool]:
    """
    Validate, deduplicate by SHA-256 content hash, store file safely on disk,
    and persist an initial Document record in PostgreSQL.
    """
    safe_name, extension = validate_upload_file(filename, content_type, content)
    content_hash = compute_sha256(content)

    existing = db.scalar(
        select(Document)
        .where(Document.content_hash == content_hash)
        .where(Document.status.in_(["uploaded", "processing", "indexed"]))
        .order_by(Document.created_at.desc())
    )
    if existing is not None:
        return existing, True

    doc_id = str(uuid.uuid4())
    upload_dir = settings.upload_path
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_file = upload_dir / f"{doc_id}{extension}"
    stored_file.write_bytes(content)

    clean_title = (title or "").strip() or Path(safe_name).stem.replace("_", " ").replace("-", " ").strip()
    doc = Document(
        id=doc_id,
        filename=safe_name,
        stored_path=str(stored_file),
        extension=extension,
        mime_type=content_type,
        file_size_bytes=len(content),
        content_hash=content_hash,
        title=clean_title or safe_name,
        publisher=(publisher or "").strip() or None,
        publication_date=(publication_date or "").strip() or None,
        source_url=(source_url or "").strip() or None,
        source_type=(source_type or "user_upload_unverified").strip(),
        verified_source=bool(verified_source),
        language=(language or "unknown").strip().lower(),
        crops=_normalize_tag_list(crops),
        topics=_normalize_tag_list(topics),
        geographic_scope=(geographic_scope or "").strip() or None,
        status="uploaded",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc, False


def schedule_document_processing(
    background_tasks: BackgroundTasks | None,
    document_id: str,
    *,
    run_sync: bool = False,
) -> None:
    """Schedule background ingestion or run synchronously when explicitly requested."""
    if run_sync or background_tasks is None:
        process_document_background(document_id)
    else:
        background_tasks.add_task(process_document_background, document_id)


def process_document_background(document_id: str) -> None:
    """Background worker wrapper creating an isolated DB session."""
    db = SessionLocal()
    try:
        process_document(db, document_id)
    finally:
        db.close()


def process_document(db: Session, document_id: str) -> Document:
    """
    Execute the complete ingestion pipeline for a Document:
    extract -> clean -> chunk -> embed -> save chunks -> upsert Qdrant -> mark indexed.
    """
    doc = db.get(Document, document_id)
    if doc is None:
        raise ValueError(f"Document '{document_id}' not found.")

    doc.status = "processing"
    doc.failure_reason = None
    doc.updated_at = _utc_now()
    db.commit()

    try:
        if not doc.stored_path or not Path(doc.stored_path).is_file():
            raise FileNotFoundError("Original uploaded file is missing from storage.")

        content = Path(doc.stored_path).read_bytes()
        parsed = parse_document_structured(filename=doc.filename, content=content)

        doc_language = doc.language if doc.language != "unknown" else parsed["language"]
        candidates = chunk_document_segments(
            segments=parsed["segments"],
            document_language=doc_language,
            base_crops=doc.crops,
            base_topics=doc.topics,
        )
        if not candidates:
            raise ValueError("Document yielded zero valid text chunks.")

        # Idempotent retry: clear previous chunks and Qdrant points before writing new ones
        vector_store.delete_document_vectors(doc.id)
        db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete()
        db.flush()

        chunk_models: list[DocumentChunk] = []
        merged_crops = set(doc.crops or [])
        merged_topics = set(doc.topics or [])

        for cand in candidates:
            merged_crops.update(cand.crops)
            merged_topics.update(cand.topics)
            chunk_models.append(
                DocumentChunk(
                    id=str(uuid.uuid4()),
                    document_id=doc.id,
                    chunk_index=cand.chunk_index,
                    page_number=cand.page_number,
                    section_title=cand.section_title,
                    text=cand.text,
                    character_count=cand.character_count,
                    content_hash=cand.content_hash,
                    extraction_method=cand.extraction_method,
                    ocr_used=cand.ocr_used,
                    language=cand.language,
                    crops=cand.crops,
                    topics=cand.topics,
                )
            )

        texts = [chunk.text for chunk in chunk_models]
        vectors = embedding_service.embed_documents(texts)
        if len(vectors) != len(chunk_models) or not vectors[0]:
            raise RuntimeError("Embedding generation returned invalid vector batch.")

        doc.language = doc_language
        doc.crops = sorted(merged_crops)
        doc.topics = sorted(merged_topics)
        doc.extraction_method = parsed["extraction_method"]
        doc.ocr_used = bool(parsed["ocr_used"])
        doc.page_count = parsed["page_count"]
        doc.character_count = parsed["character_count"]
        doc.chunk_count = len(chunk_models)
        doc.embedding_model = embedding_service.model
        doc.embedding_dimension = len(vectors[0])

        db.add_all(chunk_models)
        db.flush()

        # Upsert into Qdrant before marking indexed
        vector_store.upsert_document_chunks(doc, chunk_models, vectors)

        doc.status = "indexed"
        doc.failure_reason = None
        doc.indexed_at = _utc_now()
        doc.updated_at = _utc_now()
        db.commit()
        db.refresh(doc)
        return doc

    except Exception as exc:
        logger.exception("Failed to process document %s", document_id)
        db.rollback()
        try:
            vector_store.delete_document_vectors(document_id)
        except Exception:
            logger.warning("Cleanup of Qdrant points failed for %s during rollback", document_id)

        failed_doc = db.get(Document, document_id)
        if failed_doc is not None:
            failed_doc.status = "failed"
            failed_doc.failure_reason = str(exc)[:1000]
            failed_doc.updated_at = _utc_now()
            db.commit()
            db.refresh(failed_doc)
            return failed_doc
        raise


def list_documents(
    db: Session,
    *,
    query: str | None = None,
    status: str | None = None,
    language: str | None = None,
    crop: str | None = None,
    topic: str | None = None,
    verified_only: bool = False,
) -> list[Document]:
    stmt = select(Document).order_by(Document.created_at.desc())
    if status:
        stmt = stmt.where(Document.status == status)
    if language and language not in {"all", "auto"}:
        stmt = stmt.where(Document.language == language)
    if verified_only:
        stmt = stmt.where(Document.verified_source.is_(True))

    docs = list(db.scalars(stmt).all())

    if query:
        q = query.strip().lower()
        docs = [
            d
            for d in docs
            if q in d.title.lower()
            or q in d.filename.lower()
            or (d.publisher and q in d.publisher.lower())
        ]
    if crop:
        c = crop.strip().lower()
        docs = [d for d in docs if any(c == item.lower() for item in (d.crops or []))]
    if topic:
        t = topic.strip().lower()
        docs = [d for d in docs if any(t == item.lower() for item in (d.topics or []))]

    return docs


def get_document(db: Session, document_id: str) -> Document | None:
    return db.get(Document, document_id)


def list_document_chunks(db: Session, document_id: str) -> list[DocumentChunk]:
    stmt = (
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_index.asc())
    )
    return list(db.scalars(stmt).all())


def delete_document(db: Session, document_id: str) -> bool:
    doc = db.get(Document, document_id)
    if doc is None:
        return False

    vector_store.delete_document_vectors(document_id)

    if doc.stored_path:
        stored = Path(doc.stored_path)
        if stored.is_file():
            stored.unlink(missing_ok=True)

    db.delete(doc)
    db.commit()
    return True
