from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.postgres import get_db
from app.schemas.chat import (
    ConversationDetail,
    ConversationListResponse,
    ConversationSummary,
    MessageOut,
)
from app.schemas.common import DeleteResponse
from app.schemas.source import SourceReference
from app.services import conversation_service


router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get("", response_model=ConversationListResponse)
def list_conversations(db: Session = Depends(get_db)) -> ConversationListResponse:
    rows = conversation_service.list_conversations(db)
    items = [ConversationSummary(**row) for row in rows]
    return ConversationListResponse(items=items, total=len(items))


@router.get("/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation_id: str, db: Session = Depends(get_db)) -> ConversationDetail:
    conv = conversation_service.get_conversation_detail(db, conversation_id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    messages = [
        MessageOut(
            id=msg.id,
            conversation_id=msg.conversation_id,
            role=msg.role,
            content=msg.content,
            insufficient_evidence=msg.insufficient_evidence,
            generation_mode=msg.generation_mode,
            sources=[SourceReference(**src) for src in (msg.sources_json or [])],
            clarifying_questions=list(msg.clarifying_questions_json or []),
            retrieval_diagnostics=msg.retrieval_meta_json,
            created_at=msg.created_at,
        )
        for msg in conv.messages
    ]

    return ConversationDetail(
        id=conv.id,
        title=conv.title,
        language=conv.language,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=messages,
    )


@router.delete("/{conversation_id}", response_model=DeleteResponse)
def delete_conversation(conversation_id: str, db: Session = Depends(get_db)) -> DeleteResponse:
    deleted = conversation_service.delete_conversation(db, conversation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return DeleteResponse(
        status="deleted",
        id=conversation_id,
        message="Conversation deleted.",
    )
