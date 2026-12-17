from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.services.reranking_service import reranking_service
from app.services.retrieval_service import hybrid_retrieve


@dataclass(slots=True)
class EvalCase:
    case_id: str
    question: str
    language: str
    expected_keywords: list[str]
    expected_insufficient: bool = False


def evaluate_retrieval_cases(db: Session, cases: list[EvalCase], top_k: int = 5) -> dict:
    """
    Compute Recall@K, Precision@K, MRR, and insufficient-evidence accuracy
    comparing hybrid retrieval before and after reranking.
    """
    if not cases:
        return {"total_cases": 0}

    answerable = [c for c in cases if not c.expected_insufficient]
    unanswerable = [c for c in cases if c.expected_insufficient]

    def score_hit(text: str, keywords: list[str]) -> bool:
        lower = text.lower()
        return any(kw.lower() in lower for kw in keywords)

    pre_recalls: list[float] = []
    pre_mrrs: list[float] = []
    post_recalls: list[float] = []
    post_precisions: list[float] = []
    post_mrrs: list[float] = []

    for case in answerable:
        res = hybrid_retrieve(db, case.question, top_k=max(top_k * 2, 10))
        raw_top = res["candidates"][:top_k]
        reranked_top, _ = reranking_service.rerank(case.question, res["candidates"], top_k=top_k)

        pre_hits = [score_hit(c.text, case.expected_keywords) for c in raw_top]
        post_hits = [score_hit(c.text, case.expected_keywords) for c in reranked_top]

        pre_recalls.append(1.0 if any(pre_hits) else 0.0)
        pre_mrrs.append(next((1.0 / (i + 1) for i, h in enumerate(pre_hits) if h), 0.0))

        post_recalls.append(1.0 if any(post_hits) else 0.0)
        post_precisions.append(sum(1 for h in post_hits if h) / max(1, len(post_hits)))
        post_mrrs.append(next((1.0 / (i + 1) for i, h in enumerate(post_hits) if h), 0.0))

    insufficient_correct = 0
    for case in unanswerable:
        res = hybrid_retrieve(db, case.question, top_k=top_k)
        reranked_top, _ = reranking_service.rerank(case.question, res["candidates"], top_k=top_k)
        top_score = reranked_top[0].final_score if reranked_top else 0.0
        if not reranked_top or top_score < 0.22:
            insufficient_correct += 1

    return {
        "total_cases": len(cases),
        "answerable_cases": len(answerable),
        "unanswerable_cases": len(unanswerable),
        "pre_rerank_recall_at_k": round(sum(pre_recalls) / max(1, len(pre_recalls)), 4),
        "pre_rerank_mrr": round(sum(pre_mrrs) / max(1, len(pre_mrrs)), 4),
        "post_rerank_recall_at_k": round(sum(post_recalls) / max(1, len(post_recalls)), 4),
        "post_rerank_precision_at_k": round(sum(post_precisions) / max(1, len(post_precisions)), 4),
        "post_rerank_mrr": round(sum(post_mrrs) / max(1, len(post_mrrs)), 4),
        "insufficient_evidence_accuracy": (
            round(insufficient_correct / len(unanswerable), 4) if unanswerable else None
        ),
    }
