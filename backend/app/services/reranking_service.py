from functools import lru_cache

from app.core.config import settings
from app.core.logging import logger
from app.services.retrieval_service import RetrievedChunk
from app.services.text_cleaner import normalize_for_search, tokenize_for_search


class RerankingService:
    """Reorder retrieved candidates against the original query while preserving base retrieval scores."""

    def __init__(self, provider: str | None = None, model: str | None = None) -> None:
        self.provider = (provider or settings.RERANKER_PROVIDER).strip().lower()
        self.model = (model or settings.RERANKER_MODEL).strip()

    def rerank(
        self,
        query: str,
        candidates: list[RetrievedChunk],
        *,
        top_k: int | None = None,
        enabled: bool = True,
    ) -> tuple[list[RetrievedChunk], str]:
        if not candidates:
            return [], "none"

        limit = max(1, top_k or settings.RETRIEVAL_FINAL_K)
        if not enabled or self.provider == "none":
            return candidates[:limit], "none"

        if self.provider == "fastembed":
            try:
                reranked = self._rerank_fastembed(query, candidates)
                return reranked[:limit], f"fastembed:{self.model}"
            except Exception as exc:
                logger.warning("FastEmbed cross-encoder reranker unavailable (%s); using lexical reranker", exc)

        reranked = self._rerank_lexical(query, candidates)
        return reranked[:limit], "lexical"

    def _rerank_fastembed(self, query: str, candidates: list[RetrievedChunk]) -> list[RetrievedChunk]:
        encoder = _get_cross_encoder(self.model)
        docs = [cand.text for cand in candidates]
        scores = list(encoder.rerank(query, docs))
        for cand, raw in zip(candidates, scores):
            # Logistic normalization into (0, 1)
            import math
            norm = 1.0 / (1.0 + math.exp(-max(-10.0, min(10.0, float(raw)))))
            cand.rerank_score = round(norm, 6)
            cand.final_score = round(0.65 * cand.rerank_score + 0.35 * cand.fusion_score, 6)
        return sorted(candidates, key=lambda c: c.final_score, reverse=True)

    def _rerank_lexical(self, query: str, candidates: list[RetrievedChunk]) -> list[RetrievedChunk]:
        q_tokens = list(dict.fromkeys(tokenize_for_search(query)))
        q_norm = normalize_for_search(query)
        q_bigrams = {
            f"{q_tokens[i]} {q_tokens[i + 1]}" for i in range(max(0, len(q_tokens) - 1))
        }

        for cand in candidates:
            text_norm = normalize_for_search(cand.text)
            section_norm = normalize_for_search(cand.section_title or "")
            title_norm = normalize_for_search(cand.title)
            cand_tokens = set(tokenize_for_search(cand.text))
            heading_tokens = set(tokenize_for_search(f"{cand.title} {cand.section_title or ''}"))

            token_overlap = (
                sum(1 for t in q_tokens if t in cand_tokens) / max(1, len(q_tokens))
            )
            heading_overlap = (
                sum(1 for t in q_tokens if t in heading_tokens) / max(1, len(q_tokens))
            )
            bigram_overlap = (
                sum(1 for bg in q_bigrams if bg in text_norm) / max(1, len(q_bigrams))
                if q_bigrams
                else 0.0
            )
            exact_phrase = 1.0 if (len(q_norm) >= 6 and (q_norm in text_norm or q_norm in section_norm or q_norm in title_norm)) else 0.0

            # Combine lexical cross-features with hybrid fusion score + modest semantic confidence
            lexical_cross = (
                0.45 * token_overlap
                + 0.25 * bigram_overlap
                + 0.20 * heading_overlap
                + 0.10 * exact_phrase
            )
            semantic_signal = cand.semantic_score if cand.semantic_score is not None else cand.keyword_score or 0.0
            blended = (
                0.45 * cand.fusion_score
                + 0.35 * lexical_cross
                + 0.20 * max(0.0, min(1.0, semantic_signal))
            )
            if cand.verified_source:
                blended = min(1.0, blended + 0.02)

            cand.rerank_score = round(lexical_cross, 6)
            cand.final_score = round(blended, 6)

        return sorted(candidates, key=lambda c: c.final_score, reverse=True)


@lru_cache(maxsize=1)
def _get_cross_encoder(model_name: str):
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    return TextCrossEncoder(model_name=model_name)


reranking_service = RerankingService()
