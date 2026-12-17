from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.postgres import get_db
from app.schemas.chat import FeedbackRequest, FeedbackResponse
from app.services import conversation_service


router = APIRouter(prefix="/feedback", tags=["feedback"])


@router.post("", response_model=FeedbackResponse, status_code=status.HTTP_201_CREATED)
def submit_feedback(
    payload: FeedbackRequest,
    db: Session = Depends(get_db),
) -> FeedbackResponse:
    try:
        fb = conversation_service.record_feedback(
            db,
            message_id=payload.message_id,
            helpful=payload.helpful,
            comment=payload.comment,
        )
        return FeedbackResponse(
            id=fb.id,
            message_id=fb.message_id,
            conversation_id=fb.conversation_id,
            helpful=fb.helpful,
            comment=fb.comment,
            created_at=fb.created_at,
        )
    except ValueError as exc:
        status_code = 404 if "not found" in str(exc).lower() else 400
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc
