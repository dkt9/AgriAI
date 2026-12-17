import re

from sqlalchemy.orm import Session

from app.core.config import settings
from app.schemas.chat import SearchFilters
from app.schemas.source import SourceReference
from app.services.llm_service import llm_service
from app.services.reranking_service import reranking_service
from app.services.retrieval_service import RetrievedChunk, hybrid_retrieve
from app.services.text_cleaner import detect_language, tokenize_for_search


_CITATION_BRACKET_RE = re.compile(r"\[((?:S\d+)(?:\s*,\s*S\d+)*)\]")
_CITATION_TAG_RE = re.compile(r"\[S(\d+)\]")

_DISEASE_TERMS = (
    "disease", "blight", "wilt", "mildew", "yellow", "spot", "rot", "virus", "fungus", "symptom",
    "مرض", "أمراض", "اصفرار", "تبقع", "ذبول", "لفحة", "بياض", "عفن", "أعراض", "فيروس", "فطر",
)
_CHEMICAL_TERMS = (
    "pesticide", "fungicide", "insecticide", "herbicide", "fertilizer", "spray", "dose", "dosage", "npk", "urea",
    "مبيد", "مبيدات", "سماد", "أسمدة", "تسميد", "رش", "جرعة", "تركيز", "يوريا",
)


def _resolve_response_language(question: str, requested_language: str) -> str:
    detected = detect_language(question)
    if requested_language == "auto":
        return "ar" if detected in {"ar", "mixed"} else "en"
    if detected in {"ar", "en"} and requested_language in {"ar", "en"} and detected != requested_language:
        # Respect the actual script of the user's question when UI language differs
        return detected
    if requested_language in {"ar", "en"}:
        return requested_language
    return "ar" if detected in {"ar", "mixed"} else "en"


def _select_context_chunks(chunks: list[RetrievedChunk], max_chars: int) -> list[RetrievedChunk]:
    selected: list[RetrievedChunk] = []
    seen_texts: set[str] = set()
    used_chars = 0

    for chunk in chunks:
        normalized_sig = chunk.text[:160].strip().lower()
        if normalized_sig in seen_texts:
            continue
        if selected and used_chars + len(chunk.text) > max_chars:
            break
        selected.append(chunk)
        seen_texts.add(normalized_sig)
        used_chars += len(chunk.text)
    return selected


def _chunk_meets_evidence_bar(question: str, chunk: RetrievedChunk) -> bool:
    if chunk.final_score < settings.MIN_EVIDENCE_SCORE:
        return False

    if chunk.semantic_score is not None:
        # Either high semantic alignment (handles cross-lingual AR<->EN queries)
        # or clear lexical keyword corroboration (post-stopword BM25).
        if chunk.semantic_score >= 0.60:
            return True
        if (chunk.keyword_score or 0.0) >= 0.20:
            return True
        return False

    # Semantic search unavailable: require genuine non-stopword lexical overlap
    q_tokens = set(tokenize_for_search(question))
    c_tokens = set(tokenize_for_search(f"{chunk.title} {chunk.section_title or ''} {chunk.text}"))
    if q_tokens and not (q_tokens & c_tokens):
        return False
    return (chunk.keyword_score or 0.0) >= 0.15


def _has_sufficient_evidence(question: str, chunks: list[RetrievedChunk]) -> bool:
    if not chunks:
        return False
    return _chunk_meets_evidence_bar(question, chunks[0])


def _build_clarifying_questions(question: str, language: str) -> list[str]:
    lower = question.lower()
    is_disease = any(term in lower for term in _DISEASE_TERMS)
    if language == "ar":
        questions = [
            "ما نوع المحصول أو النبات تحديداً وما عمره أو مرحلته النموية؟",
            "ما المنطقة الجغرافية أو ظروف المناخ والتربة والري الحالية؟",
        ]
        if is_disease:
            questions.insert(
                1,
                "ما الأجزاء المصابة (الأوراق السفلية، الحديثة، الساق، الثمار، الجذور) وكيف تطورت الأعراض؟",
            )
        return questions

    questions = [
        "Which specific crop or plant variety is affected, and what growth stage is it in?",
        "What are your geographic region, soil/irrigation conditions, and recent weather?",
    ]
    if is_disease:
        questions.insert(
            1,
            "Which plant parts show symptoms (older vs. new leaves, stems, fruits, roots) and how quickly did they spread?",
        )
    return questions


def _build_safety_notice(question: str, chunks: list[RetrievedChunk], language: str) -> str | None:
    combined = f"{question} " + " ".join(c.text[:400] for c in chunks)
    lower = combined.lower()
    has_chemical = any(term in lower for term in _CHEMICAL_TERMS)
    has_disease = any(term in lower for term in _DISEASE_TERMS)

    if not has_chemical and not has_disease:
        return None

    if language == "ar":
        parts = [
            "تنبيه زراعي: AgriAI مساعد معلوماتي ولا يُغني عن معاينة مهندس زراعي مختص أو أخصائي أمراض نبات في الحقل."
        ]
        if has_chemical:
            parts.append(
                "عند استخدام الأسمدة أو المبيدات، التزم دائماً بملصق المنتج الرسمي واللوائح المحلية ولا تخلط المنتجات دون إرشاد موثوق."
            )
        return " ".join(parts)

    parts = [
        "Agricultural caution: AgriAI is an informational assistant and does not replace on-site inspection by a qualified agronomist or plant pathologist."
    ]
    if has_chemical:
        parts.append(
            "Before applying any fertilizer or pesticide, always verify the official product label and local agricultural regulations, and never mix products without authoritative guidance."
        )
    return " ".join(parts)


def _chunk_to_source(chunk: RetrievedChunk, citation_id: str) -> SourceReference:
    excerpt = chunk.text[:360].strip()
    if len(chunk.text) > 360:
        excerpt += "..."
    return SourceReference(
        citation_id=citation_id,
        document_id=chunk.document_id,
        chunk_id=chunk.chunk_id,
        title=chunk.title,
        publisher=chunk.publisher,
        publication_date=chunk.publication_date,
        page=chunk.page_number,
        section=chunk.section_title,
        excerpt=excerpt,
        source_url=chunk.source_url,
        source_type=chunk.source_type,
        verified_source=chunk.verified_source,
        extraction_method=chunk.extraction_method,
        ocr_used=chunk.ocr_used,
        language=chunk.language,
        crops=chunk.crops,
        topics=chunk.topics,
        geographic_scope=chunk.geographic_scope,
        score=round(chunk.final_score, 4),
        retrieval_methods=chunk.retrieval_methods,
    )


def _build_prompts(
    question: str,
    context_chunks: list[RetrievedChunk],
    language: str,
) -> tuple[str, str]:
    target_lang = "Arabic" if language == "ar" else "English"
    system_prompt = f"""You are AgriAI, a grounded agricultural knowledge assistant.
Respond in {target_lang}.

Strict Grounding & Agricultural Safety Rules:
1. Answer ONLY using facts supported by the numbered context passages ([S1], [S2], ...) below.
2. NEVER invent sources, authors, studies, page numbers, pesticide application rates, mixing instructions, or regional rules.
3. Cite supporting sources inline using [S1], [S2], etc., matching the exact passage numbers provided.
4. Distinguish clearly between evidence stated in the sources and possible causes or hypotheses. Do not present an uncertain text description as a confirmed plant disease diagnosis.
5. Preserve scientific names, measurements, dosages, units, and negations accurately.
6. If the passages indicate a specific region or climate, note that geographic applicability; do not assume recommendations apply unchanged everywhere.
7. For pesticide/fertilizer topics, remind the user to verify the product label and local regulations.
8. If the passages do not sufficiently answer part of the question, state clearly what is missing and ask relevant clarifying questions.
"""

    context_blocks: list[str] = []
    for idx, chunk in enumerate(context_chunks, start=1):
        meta_parts = [
            f"Title: {chunk.title}",
            f"Publisher: {chunk.publisher or 'Unknown'}",
            f"Verified: {'Yes' if chunk.verified_source else 'Unverified upload'}",
        ]
        if chunk.page_number is not None:
            meta_parts.append(f"Page: {chunk.page_number}")
        if chunk.section_title:
            meta_parts.append(f"Section: {chunk.section_title}")
        if chunk.geographic_scope:
            meta_parts.append(f"Region: {chunk.geographic_scope}")
        if chunk.ocr_used:
            meta_parts.append("Extraction: OCR-derived (verify critical numbers)")

        header = f"[S{idx}] " + " | ".join(meta_parts)
        context_blocks.append(f"{header}\n{chunk.text}")

    user_prompt = (
        "Retrieved agricultural reference passages:\n\n"
        + "\n\n---\n\n".join(context_blocks)
        + f"\n\nUser Question:\n{question}\n\n"
        "Provide a clear, practical, source-grounded answer using inline citations like [S1]."
    )
    return system_prompt, user_prompt


def _build_extractive_answer(
    question: str,
    context_chunks: list[RetrievedChunk],
    language: str,
    clarifying_questions: list[str],
    provider_error: str | None = None,
) -> str:
    """
    Deterministic source-grounded answer built exclusively from verified retrieved passages
    when no external LLM provider is configured or reachable.
    """
    if language == "ar":
        lines = [
            "### النتائج المستخرجة من المصادر الزراعية المفهرسة",
        ]
        if provider_error:
            lines.append(
                f"*(ملاحظة: تعذر الاتصال بنموذج التوليد المُعد، لذا تم عرض المقتطفات الموثقة المسترجعة مباشرةً: {provider_error})*"
            )
        else:
            lines.append(
                "*(ملاحظة: يعمل النظام حالياً بوضع الاستخلاص الموثق المباشر بدون نموذج توليد خارجي مُفعّل، لذلك تُعرض المقاطع المطابقة من المراجع كما هي دون اختلاق أي معلومات.)*"
            )
        lines.append("")
        for idx, chunk in enumerate(context_chunks, start=1):
            loc = []
            if chunk.page_number is not None:
                loc.append(f"صفحة {chunk.page_number}")
            if chunk.section_title:
                loc.append(chunk.section_title)
            loc_str = f" ({' — '.join(loc)})" if loc else ""
            snippet = chunk.text[:480].strip() + ("..." if len(chunk.text) > 480 else "")
            lines.append(f"- **[S{idx}] {chunk.title}**{loc_str}: {snippet}")
        if any(term in question.lower() for term in _DISEASE_TERMS):
            lines.append("")
            lines.append("#### تفاصيل تساعد على تضييق التشخيص المحتمل:")
            for q in clarifying_questions:
                lines.append(f"- {q}")
        return "\n".join(lines)

    lines = [
        "### Grounded Findings from Indexed Agricultural Sources",
    ]
    if provider_error:
        lines.append(
            f"*(Note: External LLM generation was unavailable ({provider_error}), so verified retrieved passages are presented directly.)*"
        )
    else:
        lines.append(
            "*(Note: Running in strict extractive evidence mode with no external LLM configured; showing verified matching passages directly without inventing conclusions.)*"
        )
    lines.append("")
    for idx, chunk in enumerate(context_chunks, start=1):
        loc = []
        if chunk.page_number is not None:
            loc.append(f"p. {chunk.page_number}")
        if chunk.section_title:
            loc.append(chunk.section_title)
        loc_str = f" ({', '.join(loc)})" if loc else ""
        snippet = chunk.text[:480].strip() + ("..." if len(chunk.text) > 480 else "")
        lines.append(f"- **[S{idx}] {chunk.title}**{loc_str}: {snippet}")

    if any(term in question.lower() for term in _DISEASE_TERMS):
        lines.append("")
        lines.append("#### Helpful Details to Narrow Down Possible Causes:")
        for q in clarifying_questions:
            lines.append(f"- {q}")
    return "\n".join(lines)


def _validate_and_map_sources(
    answer_text: str,
    context_chunks: list[RetrievedChunk],
) -> tuple[str, list[SourceReference]]:
    """
    Expand multi-citation brackets like [S1, S2], strip any hallucinated [S99] tags,
    and return grounded SourceReference items mapped strictly to retrieved chunks.
    """
    valid_range = set(range(1, len(context_chunks) + 1))

    def replace_bracket(match: re.Match[str]) -> str:
        raw_items = [item.strip() for item in match.group(1).split(",")]
        kept = []
        for item in raw_items:
            if item.startswith("S") and item[1:].isdigit():
                idx = int(item[1:])
                if idx in valid_range:
                    kept.append(f"[S{idx}]")
        return " ".join(kept)

    cleaned_answer = _CITATION_BRACKET_RE.sub(replace_bracket, answer_text)
    cleaned_answer = re.sub(r"[ \t]{2,}", " ", cleaned_answer).strip()

    cited_indices: list[int] = []
    for match in _CITATION_TAG_RE.finditer(cleaned_answer):
        idx = int(match.group(1))
        if idx in valid_range and idx not in cited_indices:
            cited_indices.append(idx)

    # If an LLM returned prose without inline [Sk] tags, still return the top verified sources
    # that were actually passed in the grounded prompt (never fake sources).
    if not cited_indices:
        cited_indices = list(range(1, len(context_chunks) + 1))

    sources = [
        _chunk_to_source(context_chunks[idx - 1], citation_id=f"S{idx}")
        for idx in cited_indices
    ]
    return cleaned_answer, sources


def answer_question(
    db: Session,
    *,
    question: str,
    language: str = "auto",
    filters: SearchFilters | None = None,
    history: list[dict] | None = None,
) -> dict:
    """
    Run the end-to-end AgriAI RAG pipeline:
    retrieve -> rerank -> check sufficiency -> prompt LLM (or extractive mode) -> validate citations.
    """
    target_lang = _resolve_response_language(question, language)
    retrieval_result = hybrid_retrieve(
        db,
        question,
        top_k=settings.RETRIEVAL_TOP_K,
        filters=filters,
    )
    candidates = retrieval_result["candidates"]
    reranked, reranker_used = reranking_service.rerank(
        question,
        candidates,
        top_k=settings.RETRIEVAL_FINAL_K,
        enabled=True,
    )
    all_selected = _select_context_chunks(reranked, settings.MAX_CONTEXT_CHARS)
    context_chunks = [c for c in all_selected if _chunk_meets_evidence_bar(question, c)]

    clarifying = _build_clarifying_questions(question, target_lang)

    if not _has_sufficient_evidence(question, context_chunks):
        if target_lang == "ar":
            insufficient_msg = (
                "لا توجد أدلة كافية في قاعدة المعرفة الزراعية المفهرسة حالياً للإجابة عن هذا السؤال بدقة وموثوقية.\n\n"
                "لضمان عدم تقديم معلومات غير مدعومة بالمصادر، يرجى رفع مرجع زراعي موثوق ذي صلة أو تزويدي بالتفاصيل التالية:"
            )
        else:
            insufficient_msg = (
                "There is insufficient evidence in the currently indexed agricultural knowledge base to answer this question reliably.\n\n"
                "To avoid making unsupported claims, please upload relevant agricultural references or share additional context:"
            )
        return {
            "answer": insufficient_msg,
            "language": target_lang,
            "insufficient_evidence": True,
            "generation_mode": "insufficient_evidence",
            "sources": [],
            "clarifying_questions": clarifying,
            "safety_notice": _build_safety_notice(question, [], target_lang),
            "retrieval_diagnostics": {
                "semantic_available": retrieval_result["semantic_available"],
                "reranker_used": reranker_used,
                "candidate_count": len(candidates),
                "top_score": round(context_chunks[0].final_score, 4) if context_chunks else 0.0,
            },
        }

    system_prompt, user_prompt = _build_prompts(question, context_chunks, target_lang)
    llm_result = llm_service.generate(system_prompt, user_prompt, history=history)

    if llm_result.text:
        answer_text, sources = _validate_and_map_sources(llm_result.text, context_chunks)
    else:
        answer_text = _build_extractive_answer(
            question,
            context_chunks,
            target_lang,
            clarifying,
            provider_error=llm_result.provider_error,
        )
        _, sources = _validate_and_map_sources(answer_text, context_chunks)

    return {
        "answer": answer_text,
        "language": target_lang,
        "insufficient_evidence": False,
        "generation_mode": llm_result.generation_mode,
        "sources": [src.model_dump() for src in sources],
        "clarifying_questions": clarifying if any(term in question.lower() for term in _DISEASE_TERMS) else [],
        "safety_notice": _build_safety_notice(question, context_chunks, target_lang),
        "retrieval_diagnostics": {
            "semantic_available": retrieval_result["semantic_available"],
            "reranker_used": reranker_used,
            "candidate_count": len(candidates),
            "selected_count": len(context_chunks),
            "top_score": round(context_chunks[0].final_score, 4),
            "fallback_used": llm_result.fallback_used,
        },
    }
