from collections import Counter
from dataclasses import dataclass, field
import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.models.document import Document, DocumentChunk
from app.schemas.chat import SearchFilters
from app.services.embedding_service import EmbeddingError, embedding_service
from app.services.text_cleaner import detect_language, normalize_for_search, tokenize_for_search
from app.services.vector_store import vector_store


@dataclass(slots=True)
class RetrievedChunk:
    chunk_id: str
    document_id: str
    title: str
    publisher: str | None
    publication_date: str | None
    source_url: str | None
    page_number: int | None
    section_title: str | None
    text: str
    language: str
    crops: list[str]
    topics: list[str]
    source_type: str
    verified_source: bool
    geographic_scope: str | None
    extraction_method: str
    ocr_used: bool
    semantic_score: float | None = None
    keyword_score: float | None = None
    fusion_score: float = 0.0
    rerank_score: float | None = None
    final_score: float = 0.0
    retrieval_methods: list[str] = field(default_factory=list)


def _matches_filters(doc: Document, chunk: DocumentChunk, filters: SearchFilters | None) -> bool:
    if not filters:
        return True
    if filters.document_ids and doc.id not in filters.document_ids:
        return False
    if filters.verified_only and not doc.verified_source:
        return False
    if filters.source_type and doc.source_type != filters.source_type:
        return False
    if filters.geographic_scope:
        if not doc.geographic_scope or filters.geographic_scope.lower() not in doc.geographic_scope.lower():
            return False
    if filters.language and filters.language not in {"auto", "all"}:
        if chunk.language not in {filters.language, "mixed", "unknown"}:
            return False
    if filters.crop:
        wanted_crops = {c.strip().lower() for c in filters.crop if c.strip()}
        chunk_crops = {c.lower() for c in (chunk.crops or [])} | {c.lower() for c in (doc.crops or [])}
        if not (wanted_crops & chunk_crops):
            return False
    if filters.topic:
        wanted_topics = {t.strip().lower() for t in filters.topic if t.strip()}
        chunk_topics = {t.lower() for t in (chunk.topics or [])} | {t.lower() for t in (doc.topics or [])}
        if not (wanted_topics & chunk_topics):
            return False
    return True


def _bm25_keyword_search(
    query: str,
    rows: list[tuple[DocumentChunk, Document]],
    top_k: int,
) -> list[tuple[DocumentChunk, Document, float]]:
    """Compute bilingual BM25 + exact phrase relevance over filtered active chunks."""
    query_tokens = tokenize_for_search(query)
    if not query_tokens or not rows:
        return []

    norm_query = normalize_for_search(query)
    doc_tokens_list: list[list[str]] = []
    doc_freqs: Counter[str] = Counter()

    for chunk, doc in rows:
        searchable = f"{doc.title} {chunk.section_title or ''} {chunk.text}"
        tokens = tokenize_for_search(searchable)
        doc_tokens_list.append(tokens)
        for unique_tok in set(tokens):
            doc_freqs[unique_tok] += 1

    num_docs = len(rows)
    avg_len = sum(len(t) for t in doc_tokens_list) / max(1, num_docs)
    k1 = 1.5
    b = 0.75

    scored: list[tuple[DocumentChunk, Document, float]] = []
    query_unique = list(dict.fromkeys(query_tokens))

    for (chunk, doc), tokens in zip(rows, doc_tokens_list):
        if not tokens:
            continue
        tf = Counter(tokens)
        doc_len = len(tokens)
        bm25 = 0.0
        matched_terms = 0
        for qtok in query_unique:
            freq = tf.get(qtok, 0)
            if freq == 0:
                continue
            matched_terms += 1
            df = doc_freqs.get(qtok, 0)
            idf = math.log(1.0 + (num_docs - df + 0.5) / (df + 0.5))
            denom = freq + k1 * (1.0 - b + b * (doc_len / max(1.0, avg_len)))
            bm25 += idf * ((freq * (k1 + 1.0)) / denom)

        if matched_terms == 0:
            continue

        # Subtle exact-phrase / heading match boost without overriding true lexical relevance
        norm_text = normalize_for_search(f"{chunk.section_title or ''} {chunk.text}")
        phrase_boost = 1.15 if (len(norm_query) >= 6 and norm_query in norm_text) else 1.0
        coverage = matched_terms / len(query_unique)
        raw_score = bm25 * phrase_boost * (0.7 + 0.3 * coverage)
        # Squash into [0, 1) range cleanly for interpretable diagnostics
        normalized_score = raw_score / (raw_score + 2.5)
        scored.append((chunk, doc, round(normalized_score, 6)))

    scored.sort(key=lambda item: item[2], reverse=True)
    return scored[:top_k]


def _build_retrieved_chunk(chunk: DocumentChunk, doc: Document) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk.id,
        document_id=doc.id,
        title=doc.title,
        publisher=doc.publisher,
        publication_date=doc.publication_date,
        source_url=doc.source_url,
        page_number=chunk.page_number,
        section_title=chunk.section_title,
        text=chunk.text,
        language=chunk.language,
        crops=list(chunk.crops or doc.crops or []),
        topics=list(chunk.topics or doc.topics or []),
        source_type=doc.source_type,
        verified_source=doc.verified_source,
        geographic_scope=doc.geographic_scope,
        extraction_method=chunk.extraction_method,
        ocr_used=chunk.ocr_used,
    )


def hybrid_retrieve(
    db: Session,
    query: str,
    *,
    top_k: int | None = None,
    filters: SearchFilters | None = None,
) -> dict:
    """
    Execute hybrid retrieval combining semantic search (Qdrant) and keyword search (BM25)
    with Reciprocal Rank Fusion (RRF), strictly restricted to active indexed documents.
    """
    k = max(1, top_k or settings.RETRIEVAL_TOP_K)
    normalized_query = normalize_for_search(query)
    detected_language = detect_language(query)

    # Fetch active indexed documents and their chunks from PostgreSQL (source of truth)
    stmt = (
        select(DocumentChunk, Document)
        .join(Document, DocumentChunk.document_id == Document.id)
        .where(Document.status == "indexed")
    )
    if filters and filters.document_ids:
        stmt = stmt.where(Document.id.in_(filters.document_ids))

    all_active_rows = list(db.execute(stmt).all())
    filtered_rows = [
        (chunk, doc)
        for chunk, doc in all_active_rows
        if _matches_filters(doc, chunk, filters)
    ]

    if not filtered_rows:
        return {
            "query": query,
            "normalized_query": normalized_query,
            "detected_language": detected_language,
            "semantic_available": True,
            "candidates": [],
        }

    active_lookup: dict[str, tuple[DocumentChunk, Document]] = {
        chunk.id: (chunk, doc) for chunk, doc in filtered_rows
    }
    allowed_doc_ids = sorted({doc.id for _, doc in filtered_rows})

    # 1. Semantic retrieval via Qdrant
    semantic_hits: list[tuple[str, float]] = []
    semantic_available = True
    try:
        query_vector = embedding_service.embed_query(query)
        qdrant_results = vector_store.search_vectors(
            query_vector=query_vector,
            top_k=k,
            allowed_document_ids=allowed_doc_ids,
            filters=filters,
        )
        for item in qdrant_results:
            cid = item["chunk_id"]
            if cid in active_lookup:
                semantic_hits.append((cid, float(item["score"])))
    except (EmbeddingError, Exception) as exc:
        semantic_available = False
        logger.warning("Semantic retrieval unavailable; falling back to keyword search: %s", exc)

    # 2. Keyword retrieval via bilingual BM25
    bm25_results = _bm25_keyword_search(query, filtered_rows, top_k=k)
    keyword_hits: list[tuple[str, float]] = [
        (chunk.id, score) for chunk, _, score in bm25_results
    ]

    # 3. Reciprocal Rank Fusion (RRF) with deduplication
    rrf_k = 60.0
    candidates_map: dict[str, RetrievedChunk] = {}

    for rank, (cid, sem_score) in enumerate(semantic_hits, start=1):
        chunk, doc = active_lookup[cid]
        cand = candidates_map.setdefault(cid, _build_retrieved_chunk(chunk, doc))
        cand.semantic_score = round(sem_score, 6)
        cand.fusion_score += 1.0 / (rrf_k + rank)
        if "semantic" not in cand.retrieval_methods:
            cand.retrieval_methods.append("semantic")

    for rank, (cid, kw_score) in enumerate(keyword_hits, start=1):
        chunk, doc = active_lookup[cid]
        cand = candidates_map.setdefault(cid, _build_retrieved_chunk(chunk, doc))
        cand.keyword_score = round(kw_score, 6)
        cand.fusion_score += 1.0 / (rrf_k + rank)
        if "keyword" not in cand.retrieval_methods:
            cand.retrieval_methods.append("keyword")

    # Normalize RRF score cleanly relative to max possible two-list rank-1 fusion
    max_possible_rrf = (2.0 / (rrf_k + 1.0)) if semantic_available else (1.0 / (rrf_k + 1.0))
    for cand in candidates_map.values():
        cand.fusion_score = round(cand.fusion_score / max_possible_rrf, 6)
        cand.final_score = cand.fusion_score

    ordered = sorted(candidates_map.values(), key=lambda c: c.fusion_score, reverse=True)
    return {
        "query": query,
        "normalized_query": normalized_query,
        "detected_language": detected_language,
        "semantic_available": semantic_available,
        "candidates": ordered[:k],
    }
