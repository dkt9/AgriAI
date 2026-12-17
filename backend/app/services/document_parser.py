
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph
from pdf2image import convert_from_bytes
from pypdf import PdfReader
import pytesseract

from app.services.text_cleaner import (
    clean_extracted_text,
    detect_language,
    strip_repeated_headers_footers,
)


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


def parse_document(filename: str, content: bytes) -> dict:
    """
    Backward-compatible document parser entry point returning flattened text and summary metadata.
    """
    structured = parse_document_structured(filename=filename, content=content)
    return {
        "filename": structured["filename"],
        "extension": structured["extension"],
        "text": structured["text"],
        "character_count": structured["character_count"],
        "extraction_method": structured["extraction_method"],
    }


def parse_document_structured(filename: str, content: bytes) -> dict:
    """
    Extract text with per-page/section provenance, OCR flags, and table preservation.
    """
    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file format: {extension}")

    if extension == ".pdf":
        segments, method, page_count = parse_pdf_segments(content)
        segments = strip_repeated_headers_footers(segments)
        page_blocks = [
            f"[Page {seg['page_number']}]\n{seg['text']}"
            for seg in segments
            if seg.get("text", "").strip()
        ]
        combined_text = clean_text("\n\n".join(page_blocks))
    elif extension == ".docx":
        raw_text = parse_docx(content)
        method = "python-docx"
        page_count = None
        cleaned = clean_extracted_text(raw_text)
        segments = [
            {
                "page_number": None,
                "text": cleaned,
                "extraction_method": method,
                "ocr_used": False,
            }
        ]
        combined_text = clean_text(cleaned)
    else:
        raw_text = parse_text(content)
        method = "native"
        page_count = None
        cleaned = clean_extracted_text(raw_text)
        segments = [
            {
                "page_number": None,
                "text": cleaned,
                "extraction_method": method,
                "ocr_used": False,
            }
        ]
        combined_text = clean_text(cleaned)

    non_empty_segments = [seg for seg in segments if seg.get("text", "").strip()]
    if not combined_text.strip() or not non_empty_segments:
        raise ValueError("No readable text found in the document.")

    ocr_used = any(seg.get("ocr_used", False) for seg in non_empty_segments)
    language = detect_language(combined_text)

    return {
        "filename": filename,
        "extension": extension,
        "text": combined_text,
        "character_count": len(combined_text),
        "extraction_method": method,
        "ocr_used": ocr_used,
        "page_count": page_count,
        "language": language,
        "segments": non_empty_segments,
    }


def parse_pdf(content: bytes) -> tuple[str, str]:
    """Extract PDF text with per-page OCR fallback and return flattened text + method."""
    segments, method, _ = parse_pdf_segments(content)
    pages = [
        f"[Page {seg['page_number']}]\n{seg['text']}"
        for seg in segments
        if seg.get("text", "").strip()
    ]
    return "\n\n".join(pages), method


def parse_pdf_segments(content: bytes) -> tuple[list[dict], str, int]:
    """Extract PDF pages individually, applying Tesseract OCR on scanned or Arabic-encoded pages."""
    reader = PdfReader(BytesIO(content))
    total_pages = len(reader.pages)
    segments: list[dict] = []
    methods_used: set[str] = set()

    for page_number, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text() or ""
        has_arabic = any("\u0600" <= char <= "\u06FF" for char in page_text)

        if has_arabic or not is_extraction_acceptable(page_text):
            ocr_text = ocr_pdf_page(content, page_number=page_number)
            cleaned_ocr = clean_extracted_text(ocr_text)
            if cleaned_ocr.strip():
                segments.append(
                    {
                        "page_number": page_number,
                        "text": cleaned_ocr,
                        "extraction_method": "tesseract-ocr",
                        "ocr_used": True,
                    }
                )
                methods_used.add("tesseract-ocr")
                continue

        cleaned_page = clean_extracted_text(page_text)
        if cleaned_page.strip():
            segments.append(
                {
                    "page_number": page_number,
                    "text": cleaned_page,
                    "extraction_method": "pypdf",
                    "ocr_used": False,
                }
            )
            methods_used.add("pypdf")

    if methods_used == {"tesseract-ocr"}:
        summary_method = "tesseract-ocr"
    elif methods_used == {"pypdf"}:
        summary_method = "pypdf"
    elif methods_used:
        summary_method = "pypdf+tesseract-ocr"
    else:
        summary_method = "pypdf"

    return segments, summary_method, total_pages


def is_extraction_acceptable(text: str) -> bool:
    meaningful = [char for char in text if char.isalnum()]

    if len(meaningful) < 20:
        return False

    arabic_chars = sum("\u0600" <= char <= "\u06FF" for char in meaningful)
    replacement_chars = text.count("\ufffd")
    has_arabic = any("\u0600" <= char <= "\u06FF" for char in text)

    if has_arabic and arabic_chars < len(meaningful) * 0.15:
        return False

    if replacement_chars > 0:
        return False

    return True


def ocr_pdf_page(content: bytes, page_number: int) -> str:
    """Run Tesseract OCR (Arabic + English) for a specific PDF page."""
    images = convert_from_bytes(
        content,
        dpi=250,
        first_page=page_number,
        last_page=page_number,
    )
    if not images:
        return ""
    return pytesseract.image_to_string(images[0], lang="ara+eng")


def parse_pdf_with_ocr(content: bytes) -> tuple[str, str]:
    """Run Tesseract OCR across all pages of a PDF."""
    images = convert_from_bytes(content, dpi=250)
    pages = []
    for page_number, image in enumerate(images, start=1):
        page_text = pytesseract.image_to_string(image, lang="ara+eng")
        pages.append(f"[Page {page_number}]\n{page_text}")
    return "\n\n".join(pages), "tesseract-ocr"


def parse_docx(content: bytes) -> str:
    """Extract DOCX paragraphs (preserving heading hierarchy) and tables in reading order."""
    document = Document(BytesIO(content))
    blocks: list[str] = []

    for child in document.element.body.iterchildren():
        if isinstance(child, CT_P):
            paragraph = Paragraph(child, document)
            text = paragraph.text.strip()
            if not text:
                continue
            style_name = (paragraph.style.name or "") if paragraph.style else ""
            if style_name.lower().startswith("heading") and not text.startswith("#"):
                level_digits = "".join(ch for ch in style_name if ch.isdigit())
                level = min(int(level_digits), 4) if level_digits else 2
                blocks.append(f"{'#' * level} {text}")
            else:
                blocks.append(text)
        elif isinstance(child, CT_Tbl):
            table = Table(child, document)
            table_rows: list[str] = []
            for row in table.rows:
                cells = [" ".join(cell.text.split()) for cell in row.cells]
                if any(cells):
                    table_rows.append(" | ".join(cells))
            if table_rows:
                blocks.append("\n".join(table_rows))

    return "\n\n".join(blocks)


def parse_text(content: bytes) -> str:
    return content.decode("utf-8-sig")


def clean_text(text: str) -> str:
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)

