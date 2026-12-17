from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.conversation import Conversation
from app.models.feedback import Feedback
from app.models.message import Message
from app.schemas.chat import SearchFilters
from app.services.rag_service import answer_question


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _derive_title(question: str) -> str:
    cleaned = " ".join(question.split()).strip()
    if len(cleaned) <= 72:
        return cleaned or "New conversation"
    return cleaned[:69].rstrip() + "..."


def list_conversations(db: Session) -> list[dict]:
    rows = db.execute(
        select(
            Conversation,
            func.count(Message.id).label("message_count"),
        )
        .outerjoin(Message, Message.conversation_id == Conversation.id)
        .group_by(Conversation.id)
        .order_by(Conversation.updated_at.desc())
    ).all()

    return [
        {
            "id": conv.id,
            "title": conv.title,
            "language": conv.language,
            "message_count": int(msg_count or 0),
            "created_at": conv.created_at,
            "updated_at": conv.updated_at,
        }
        for conv, msg_count in rows
    ]


def get_conversation_detail(db: Session, conversation_id: str) -> Conversation | None:
    return db.get(Conversation, conversation_id)


def delete_conversation(db: Session, conversation_id: str) -> bool:
    conv = db.get(Conversation, conversation_id)
    if conv is None:
        return False
    db.delete(conv)
    db.commit()
    return True


def handle_chat_turn(
    db: Session,
    *,
    question: str,
    conversation_id: str | None = None,
    language: str = "auto",
    filters: SearchFilters | None = None,
) -> dict:
    """Persist user message, invoke grounded RAG pipeline, and store assistant reply."""
    conversation: Conversation | None = None
    if conversation_id:
        conversation = db.get(Conversation, conversation_id)
        if conversation is None:
            raise ValueError(f"Conversation '{conversation_id}' not found.")
    else:
        conversation = Conversation(
            title=_derive_title(question),
            language=language,
        )
        db.add(conversation)
        db.flush()

    history_rows = list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation.id)
            .order_by(Message.created_at.asc())
        ).all()
    )
    history = [{"role": msg.role, "content": msg.content} for msg in history_rows]

    user_msg = Message(
        conversation_id=conversation.id,
        role="user",
        content=question,
    )
    db.add(user_msg)
    db.flush()

    rag_output = answer_question(
        db,
        question=question,
        language=language,
        filters=filters,
        history=history,
    )

    assistant_msg = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=rag_output["answer"],
        insufficient_evidence=rag_output["insufficient_evidence"],
        generation_mode=rag_output["generation_mode"],
        sources_json=rag_output["sources"],
        clarifying_questions_json=rag_output["clarifying_questions"],
        retrieval_meta_json={
            **(rag_output.get("retrieval_diagnostics") or {}),
            "safety_notice": rag_output.get("safety_notice"),
        },
    )
    conversation.updated_at = _utc_now()
    if language in {"ar", "en"}:
        conversation.language = language

    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    return {
        "conversation_id": conversation.id,
        "message_id": assistant_msg.id,
        "answer": assistant_msg.content,
        "language": rag_output["language"],
        "insufficient_evidence": assistant_msg.insufficient_evidence,
        "generation_mode": assistant_msg.generation_mode or "extractive",
        "sources": assistant_msg.sources_json,
        "clarifying_questions": assistant_msg.clarifying_questions_json,
        "safety_notice": rag_output.get("safety_notice"),
        "retrieval_diagnostics": rag_output.get("retrieval_diagnostics"),
    }


def record_feedback(
    db: Session,
    *,
    message_id: str,
    helpful: bool,
    comment: str | None = None,
) -> Feedback:
    msg = db.get(Message, message_id)
    if msg is None:
        raise ValueError(f"Message '{message_id}' not found.")
    if msg.role != "assistant":
        raise ValueError("Feedback can only be recorded for assistant messages.")

    cleaned_comment = (comment or "").strip() or None
    fb = Feedback(
        message_id=msg.id,
        conversation_id=msg.conversation_id,
        helpful=bool(helpful),
        comment=cleaned_comment,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return fb
