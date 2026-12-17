from collections import Counter
import re
import unicodedata


_ARABIC_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED]")
_TATWEEL_RE = re.compile(r"\u0640")
_ARABIC_CHAR_RE = re.compile(r"[\u0600-\u06FF]")
_LATIN_CHAR_RE = re.compile(r"[A-Za-z]")
_TOKEN_RE = re.compile(r"[\w\u0600-\u06FF]+(?:[./-][\w\u0600-\u06FF]+)*", re.UNICODE)

_SEARCH_STOPWORDS = {
    # English functional words
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "by", "can", "could",
    "do", "does", "did", "for", "from", "had", "has", "have", "how", "i", "if", "in",
    "into", "is", "it", "its", "may", "might", "my", "of", "on", "or", "our", "should",
    "that", "the", "their", "there", "these", "they", "this", "those", "to", "was",
    "we", "were", "what", "when", "where", "which", "who", "why", "will", "with", "you", "your",
    # Arabic functional words (pre-normalized forms)
    "ا", "او", "الي", "الذي", "التي", "الذين", "ان", "انا", "انت", "اي", "اين", "ب", "بعد",
    "بين", "تلك", "ثم", "حيث", "حول", "خلال", "ذلك", "عن", "عند", "علي", "في", "قد",
    "كان", "كانت", "كل", "كم", "كما", "كيف", "ل", "لا", "لدي", "لماذا", "لو", "لي",
    "ما", "ماذا", "متي", "مع", "من", "منذ", "نحن", "هذا", "هذه", "هل", "هم", "هو", "هي", "و",
}


def clean_extracted_text(text: str) -> str:
    """
    Normalize whitespace and Arabic presentation forms while preserving headings,
    paragraphs, tables, negations, units, and scientific terminology.
    """
    if not text:
        return ""

    normalized = unicodedata.normalize("NFKC", text)
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")

    cleaned_lines: list[str] = []
    blank_run = 0
    for raw_line in normalized.splitlines():
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        if not line:
            blank_run += 1
            if blank_run <= 1 and cleaned_lines:
                cleaned_lines.append("")
        else:
            blank_run = 0
            cleaned_lines.append(line)

    return "\n".join(cleaned_lines).strip()


def strip_repeated_headers_footers(segments: list[dict]) -> list[dict]:
    """
    Remove repeated short header/footer lines across multi-page PDF segments
    when the same line recurs on at least 3 pages and > 50% of pages.
    """
    if len(segments) < 3:
        return segments

    first_lines: Counter[str] = Counter()
    last_lines: Counter[str] = Counter()

    split_pages: list[list[str]] = []
    for seg in segments:
        lines = [ln.strip() for ln in seg.get("text", "").splitlines() if ln.strip()]
        split_pages.append(lines)
        if lines:
            if len(lines[0]) <= 90:
                first_lines[lines[0].lower()] += 1
            if len(lines[-1]) <= 90:
                last_lines[lines[-1].lower()] += 1

    threshold = max(3, int(len(segments) * 0.5) + 1)
    repeated_headers = {line for line, count in first_lines.items() if count >= threshold}
    repeated_footers = {line for line, count in last_lines.items() if count >= threshold}

    # Avoid stripping lines that look like genuine page numbers only if unique, or strip common banners
    cleaned_segments: list[dict] = []
    for seg, lines in zip(segments, split_pages):
        updated = list(lines)
        if updated and updated[0].lower() in repeated_headers:
            updated = updated[1:]
        if updated and updated[-1].lower() in repeated_footers:
            updated = updated[:-1]
        new_seg = dict(seg)
        new_seg["text"] = "\n".join(updated).strip()
        cleaned_segments.append(new_seg)

    return cleaned_segments


def detect_language(text: str) -> str:
    """Detect whether text is primarily Arabic, English, mixed, or unknown."""
    if not text:
        return "unknown"

    ar_count = len(_ARABIC_CHAR_RE.findall(text))
    en_count = len(_LATIN_CHAR_RE.findall(text))
    total = ar_count + en_count
    if total < 5:
        return "unknown"

    ar_ratio = ar_count / total
    if ar_ratio >= 0.75:
        return "ar"
    if ar_ratio <= 0.25:
        return "en"
    return "mixed"


def normalize_arabic_text(text: str) -> str:
    """Normalize Arabic variants for robust keyword/BM25 matching."""
    text = _ARABIC_DIACRITICS_RE.sub("", text)
    text = _TATWEEL_RE.sub("", text)
    text = re.sub(r"[أإآٱ]", "ا", text)
    text = text.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    return text


def normalize_for_search(text: str) -> str:
    """Normalize bilingual English + Arabic query or passage text for lexical search."""
    if not text:
        return ""
    norm = unicodedata.normalize("NFKC", text).lower()
    norm = normalize_arabic_text(norm)
    norm = re.sub(r"\s+", " ", norm).strip()
    return norm


def tokenize_for_search(text: str) -> list[str]:
    """Tokenize bilingual text while filtering stopwords and preserving units/codes."""
    normalized = normalize_for_search(text)
    tokens = _TOKEN_RE.findall(normalized)
    return [
        tok
        for tok in tokens
        if (len(tok) > 1 or tok.isdigit()) and tok not in _SEARCH_STOPWORDS
    ]
