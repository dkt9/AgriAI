from dataclasses import dataclass
import hashlib
import re

from app.core.config import settings
from app.services.text_cleaner import detect_language, normalize_for_search


_MARKDOWN_HEADING_RE = re.compile(r"^#{1,6}\s+(.+)$")
_NUMBERED_HEADING_RE = re.compile(r"^(?:\d+(?:\.\d+)*[.)]|[IVXLCDM]+\.)\s+([^\n]{3,90})$")
_COLON_HEADING_RE = re.compile(r"^([A-Za-z\u0600-\u06FF][A-Za-z0-9\u0600-\u06FF\s\-/]{2,70}):$")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!؟])\s+")

# Conservative bilingual crop and topic keyword hints (never override explicit metadata,
# and return empty when nothing matches cleanly).
_CROP_PATTERNS: dict[str, tuple[str, ...]] = {
    "tomato": ("tomato", "tomatoes", "solanum lycopersicum", "طماطم", "الطماطم", "بندورة"),
    "potato": ("potato", "potatoes", "solanum tuberosum", "بطاطس", "البطاطس", "بطاطا"),
    "wheat": ("wheat", "triticum", "قمح", "القمح"),
    "coffee": ("coffee", "coffea arabica", "بن", "البن", "قهوة"),
    "date_palm": ("date palm", "phoenix dactylifera", "نخيل", "النخيل", "تمور"),
    "mango": ("mango", "mangifera", "مانجو", "المانجو"),
    "grape": ("grape", "grapevine", "vitis vinifera", "عنب", "العنب"),
    "citrus": ("citrus", "lemon", "orange", "حمضيات", "ليمون", "برتقال"),
    "cucumber": ("cucumber", "خيار", "الخيار"),
    "onion": ("onion", "allium cepa", "بصل", "البصل"),
    "maize": ("maize", "corn", "zea mays", "ذرة", "الذرة"),
    "sorghum": ("sorghum", "ذرة رفيعة"),
}

_TOPIC_PATTERNS: dict[str, tuple[str, ...]] = {
    "plant_diseases": (
        "blight", "mildew", "wilt", "fungus", "fungal", "pathogen", "virus", "bacterial",
        "مرض", "أمراض", "لفحة", "بياض", "ذبول", "فطري", "فطريات", "بكتيري", "فيروس",
    ),
    "pests": (
        "aphid", "whitefly", "mite", "thrips", "nematode", "borer", "pest", "insect",
        "آفة", "آفات", "حشرة", "حشرات", "من", "ذبابة بيضاء", "أكاروس", "نيماتودا",
    ),
    "nutrient_deficiency": (
        "nitrogen", "phosphorus", "potassium", "chlorosis", "deficiency", "iron", "magnesium", "calcium",
        "نقص", "نيتروجين", "فوسفور", "بوتاسيوم", "اصفرار", "كلوروز", "حديد", "مغنيسيوم", "كالسيوم",
    ),
    "soil": (
        "soil", "ph", "salinity", "organic matter", "compost", "loam", "drainage",
        "تربة", "التربة", "حموضة", "ملوحة", "مادة عضوية", "سماد عضوي", "تصريف",
    ),
    "irrigation": (
        "irrigation", "drip", "watering", "moisture", "drought", "water stress",
        "ري", "الري", "تنقيط", "رطوبة", "جفاف", "إجهاد مائي",
    ),
    "fertilizers": (
        "fertilizer", "fertilisation", "npk", "urea", "foliar", "dosage",
        "سماد", "تسميد", "يوريا", "ورقي", "جرعة",
    ),
    "post_harvest": (
        "harvest", "post-harvest", "storage", "shelf life", "grading",
        "حصاد", "ما بعد الحصاد", "تخزين",
    ),
}


@dataclass(slots=True)
class ChunkCandidate:
    chunk_index: int
    page_number: int | None
    section_title: str | None
    text: str
    character_count: int
    content_hash: str
    extraction_method: str
    ocr_used: bool
    language: str
    crops: list[str]
    topics: list[str]


def _detect_heading(line: str) -> str | None:
    stripped = line.strip()
    if not stripped or len(stripped) > 100:
        return None
    md_match = _MARKDOWN_HEADING_RE.match(stripped)
    if md_match:
        return md_match.group(1).strip()
    num_match = _NUMBERED_HEADING_RE.match(stripped)
    if num_match and not stripped.endswith("."):
        return stripped
    colon_match = _COLON_HEADING_RE.match(stripped)
    if colon_match:
        return colon_match.group(1).strip()
    return None


def _split_sections(text: str) -> list[tuple[str | None, list[str]]]:
    """Group paragraphs under their nearest section heading without crossing headings."""
    sections: list[tuple[str | None, list[str]]] = []
    current_heading: str | None = None
    current_paragraphs: list[str] = []
    paragraph_lines: list[str] = []

    def flush_paragraph() -> None:
        nonlocal paragraph_lines
        if paragraph_lines:
            current_paragraphs.append("\n".join(paragraph_lines).strip())
            paragraph_lines = []

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            flush_paragraph()
            continue

        heading = _detect_heading(stripped)
        if heading:
            flush_paragraph()
            if current_paragraphs:
                sections.append((current_heading, current_paragraphs))
                current_paragraphs = []
            current_heading = heading
        else:
            paragraph_lines.append(stripped)

    flush_paragraph()
    if current_paragraphs:
        sections.append((current_heading, current_paragraphs))

    return sections


def _split_long_paragraph(paragraph: str, max_chars: int, overlap_chars: int) -> list[str]:
    if len(paragraph) <= max_chars:
        return [paragraph]

    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(paragraph) if s.strip()]
    if len(sentences) <= 1:
        # Hard fallback on word boundaries
        words = paragraph.split()
        pieces: list[str] = []
        buf: list[str] = []
        cur_len = 0
        for word in words:
            added = len(word) + (1 if buf else 0)
            if buf and cur_len + added > max_chars:
                pieces.append(" ".join(buf))
                overlap_buf: list[str] = []
                overlap_len = 0
                for prev in reversed(buf):
                    if overlap_len + len(prev) + 1 > overlap_chars:
                        break
                    overlap_buf.insert(0, prev)
                    overlap_len += len(prev) + 1
                buf = overlap_buf
                cur_len = sum(len(w) for w in buf) + max(0, len(buf) - 1)
            buf.append(word)
            cur_len += added
        if buf:
            pieces.append(" ".join(buf))
        return pieces

    pieces = []
    current: list[str] = []
    current_len = 0
    for sentence in sentences:
        if len(sentence) > max_chars:
            if current:
                pieces.append(" ".join(current))
                current = []
                current_len = 0
            pieces.extend(_split_long_paragraph(sentence, max_chars, overlap_chars))
            continue

        added = len(sentence) + (1 if current else 0)
        if current and current_len + added > max_chars:
            pieces.append(" ".join(current))
            overlap_sentences: list[str] = []
            overlap_len = 0
            for prev in reversed(current):
                if overlap_len + len(prev) + 1 > overlap_chars:
                    break
                overlap_sentences.insert(0, prev)
                overlap_len += len(prev) + 1
            current = overlap_sentences
            current_len = sum(len(s) for s in current) + max(0, len(current) - 1)
        current.append(sentence)
        current_len += added

    if current:
        pieces.append(" ".join(current))
    return pieces


def infer_agricultural_tags(
    text: str,
    base_crops: list[str] | None = None,
    base_topics: list[str] | None = None,
) -> tuple[list[str], list[str]]:
    """
    Merge explicit document tags with conservative keyword matches in the chunk.
    Does not fabricate categories when nothing is present.
    """
    norm = normalize_for_search(text)
    crops = {c.strip().lower() for c in (base_crops or []) if c.strip()}
    topics = {t.strip().lower() for t in (base_topics or []) if t.strip()}

    for crop_name, terms in _CROP_PATTERNS.items():
        if any(normalize_for_search(term) in norm for term in terms):
            crops.add(crop_name)

    for topic_name, terms in _TOPIC_PATTERNS.items():
        if any(normalize_for_search(term) in norm for term in terms):
            topics.add(topic_name)

    return sorted(crops), sorted(topics)


def chunk_document_segments(
    segments: list[dict],
    chunk_size: int | None = None,
    overlap: int | None = None,
    document_language: str = "unknown",
    base_crops: list[str] | None = None,
    base_topics: list[str] | None = None,
) -> list[ChunkCandidate]:
    """
    Split extracted document segments into structure-aware chunks preserving headings,
    page numbers, extraction provenance, and agricultural context.
    """
    max_chars = max(200, chunk_size or settings.CHUNK_SIZE_CHARS)
    overlap_chars = max(0, min(overlap if overlap is not None else settings.CHUNK_OVERLAP_CHARS, max_chars // 2))

    chunks: list[ChunkCandidate] = []
    chunk_index = 0

    for seg in segments:
        seg_text = (seg.get("text") or "").strip()
        if not seg_text:
            continue
        page_number = seg.get("page_number")
        extraction_method = seg.get("extraction_method") or "native"
        ocr_used = bool(seg.get("ocr_used", False))

        sections = _split_sections(seg_text)
        for section_title, paragraphs in sections:
            packed: list[str] = []
            packed_len = 0

            def emit_chunk(parts: list[str]) -> None:
                nonlocal chunk_index
                body = "\n\n".join(parts).strip()
                if not body:
                    return
                if section_title and not body.startswith(section_title):
                    full_text = f"{section_title}\n{body}"
                else:
                    full_text = body

                lang = detect_language(full_text)
                if lang == "unknown":
                    lang = document_language

                crops, topics = infer_agricultural_tags(
                    full_text,
                    base_crops=base_crops,
                    base_topics=base_topics,
                )
                digest = hashlib.sha256(full_text.encode("utf-8")).hexdigest()
                chunks.append(
                    ChunkCandidate(
                        chunk_index=chunk_index,
                        page_number=page_number,
                        section_title=section_title,
                        text=full_text,
                        character_count=len(full_text),
                        content_hash=digest,
                        extraction_method=extraction_method,
                        ocr_used=ocr_used,
                        language=lang,
                        crops=crops,
                        topics=topics,
                    )
                )
                chunk_index += 1

            for para in paragraphs:
                if len(para) > max_chars:
                    if packed:
                        emit_chunk(packed)
                        packed = []
                        packed_len = 0
                    for sub in _split_long_paragraph(para, max_chars, overlap_chars):
                        emit_chunk([sub])
                    continue

                added = len(para) + (2 if packed else 0)
                if packed and packed_len + added > max_chars:
                    emit_chunk(packed)
                    # Paragraph-tail overlap within the same section only
                    overlap_parts: list[str] = []
                    overlap_len = 0
                    if overlap_chars > 0:
                        tail = packed[-1]
                        if len(tail) <= overlap_chars:
                            overlap_parts = [tail]
                            overlap_len = len(tail)
                    packed = overlap_parts
                    packed_len = overlap_len

                packed.append(para)
                packed_len += added

            if packed:
                emit_chunk(packed)

    return chunks
