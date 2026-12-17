from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.core.security import read_upload_bounded, require_admin_access
from app.db.postgres import get_db
from app.schemas.common import DeleteResponse
from app.schemas.document import (
    DocumentChunkListResponse,
    DocumentChunkOut,
    DocumentListResponse,
    DocumentOut,
    DocumentUploadResponse,
)
from app.services import document_service


router = APIRouter(prefix="/documents", tags=["documents"])


@router.post(
    "",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin_access)],
)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    publisher: str | None = Form(default=None),
    publication_date: str | None = Form(default=None),
    source_url: str | None = Form(default=None),
    source_type: str = Form(default="user_upload_unverified"),
    verified_source: bool = Form(default=False),
    language: str = Form(default="unknown"),
    crops: str | None = Form(default=None),
    topics: str | None = Form(default=None),
    geographic_scope: str | None = Form(default=None),
    sync: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> DocumentUploadResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required.")

    try:
        content = await read_upload_bounded(file)
        doc, deduplicated = document_service.save_uploaded_document(
            db,
            filename=file.filename,
            content_type=file.content_type,
            content=content,
            title=title,
            publisher=publisher,
            publication_date=publication_date,
            source_url=source_url,
            source_type=source_type,
            verified_source=verified_source,
            language=language,
            crops=crops,
            topics=topics,
            geographic_scope=geographic_scope,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        await file.close()

    if deduplicated:
        return DocumentUploadResponse(
            status="success",
            message="Identical document already exists in the knowledge base.",
            deduplicated=True,
            document=DocumentOut.model_validate(doc),
        )

    document_service.schedule_document_processing(
        background_tasks,
        doc.id,
        run_sync=sync,
    )
    db.refresh(doc)

    msg = (
        "Document indexed successfully."
        if doc.status == "indexed"
        else "Document uploaded and queued for background processing."
    )
    return DocumentUploadResponse(
        status="success",
        message=msg,
        deduplicated=False,
        document=DocumentOut.model_validate(doc),
    )


@router.get("", response_model=DocumentListResponse)
def list_documents(
    query: str | None = Query(default=None),
    doc_status: str | None = Query(default=None, alias="status"),
    language: str | None = Query(default=None),
    crop: str | None = Query(default=None),
    topic: str | None = Query(default=None),
    verified_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> DocumentListResponse:
    docs = document_service.list_documents(
        db,
        query=query,
        status=doc_status,
        language=language,
        crop=crop,
        topic=topic,
        verified_only=verified_only,
    )
    items = [DocumentOut.model_validate(doc) for doc in docs]
    return DocumentListResponse(items=items, total=len(items))


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: str, db: Session = Depends(get_db)) -> DocumentOut:
    doc = document_service.get_document(db, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return DocumentOut.model_validate(doc)


@router.get("/{document_id}/chunks", response_model=DocumentChunkListResponse)
def get_document_chunks(document_id: str, db: Session = Depends(get_db)) -> DocumentChunkListResponse:
    doc = document_service.get_document(db, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    chunks = document_service.list_document_chunks(db, document_id)
    items = [DocumentChunkOut.model_validate(c) for c in chunks]
    return DocumentChunkListResponse(document_id=document_id, items=items, total=len(items))


@router.post(
    "/{document_id}/reindex",
    response_model=DocumentUploadResponse,
    dependencies=[Depends(require_admin_access)],
)
def reindex_document(
    document_id: str,
    background_tasks: BackgroundTasks,
    sync: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> DocumentUploadResponse:
    doc = document_service.get_document(db, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    doc.status = "uploaded"
    doc.failure_reason = None
    db.commit()

    document_service.schedule_document_processing(
        background_tasks,
        doc.id,
        run_sync=sync,
    )
    db.refresh(doc)

    msg = (
        "Document re-indexed successfully."
        if doc.status == "indexed"
        else "Document queued for re-indexing."
    )
    return DocumentUploadResponse(
        status="success",
        message=msg,
        deduplicated=False,
        document=DocumentOut.model_validate(doc),
    )


@router.delete(
    "/{document_id}",
    response_model=DeleteResponse,
    dependencies=[Depends(require_admin_access)],
)
def delete_document(document_id: str, db: Session = Depends(get_db)) -> DeleteResponse:
    deleted = document_service.delete_document(db, document_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found.")
    return DeleteResponse(
        status="deleted",
        id=document_id,
        message="Document, stored file, database chunks, and Qdrant vectors deleted.",
    )
