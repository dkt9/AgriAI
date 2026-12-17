from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.postgres import get_db
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    SearchHitOut,
    SearchRequest,
    SearchResponse,
)
from app.services import conversation_service
from app.services.reranking_service import reranking_service
from app.services.retrieval_service import hybrid_retrieve


router = APIRouter(tags=["chat"])


@router.post("/search", response_model=SearchResponse)
def search_knowledge_base(
    payload: SearchRequest,
    db: Session = Depends(get_db),
) -> SearchResponse:
    result = hybrid_retrieve(
        db,
        payload.query,
        top_k=max(payload.top_k * 2, 10),
        filters=payload.filters,
    )
    reranked, reranker_used = reranking_service.rerank(
        payload.query,
        result["candidates"],
        top_k=payload.top_k,
        enabled=payload.use_reranker,
    )

    hits = [
        SearchHitOut(
            chunk_id=cand.chunk_id,
            document_id=cand.document_id,
            title=cand.title,
            publisher=cand.publisher,
            page_number=cand.page_number,
            section_title=cand.section_title,
            text=cand.text,
            language=cand.language,
            crops=cand.crops,
            topics=cand.topics,
            source_type=cand.source_type,
            verified_source=cand.verified_source,
            extraction_method=cand.extraction_method,
            ocr_used=cand.ocr_used,
            semantic_score=cand.semantic_score,
            keyword_score=cand.keyword_score,
            fusion_score=cand.fusion_score,
            rerank_score=cand.rerank_score,
            final_score=cand.final_score,
            retrieval_methods=cand.retrieval_methods,
        )
        for cand in reranked
    ]

    return SearchResponse(
        query=result["query"],
        normalized_query=result["normalized_query"],
        detected_language=result["detected_language"],
        total_hits=len(hits),
        semantic_available=result["semantic_available"],
        reranker_used=reranker_used,
        hits=hits,
    )


@router.post("/chat", response_model=ChatResponse)
def ask_question(
    payload: ChatRequest,
    db: Session = Depends(get_db),
) -> ChatResponse:
    try:
        result = conversation_service.handle_chat_turn(
            db,
            question=payload.question,
            conversation_id=payload.conversation_id,
            language=payload.language,
            filters=payload.filters,
        )
        return ChatResponse(**result)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
