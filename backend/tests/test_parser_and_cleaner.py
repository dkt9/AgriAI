from io import BytesIO

from docx import Document as DocxDocument
from PIL import Image, ImageDraw
import pytest

from app.core.config import settings
from app.core.security import sanitize_filename, validate_upload_file
from app.services.chunking_service import chunk_document_segments
from app.services.document_parser import parse_document, parse_document_structured
from app.services.text_cleaner import (
    clean_extracted_text,
    detect_language,
    normalize_for_search,
    strip_repeated_headers_footers,
)


def test_parse_txt_and_markdown_preserve_content():
    md_bytes = b"# Tomato Care\n\nKeep soil pH between 6.0 and 6.8. Do not overwater."
    parsed = parse_document("tomato.md", md_bytes)
    assert parsed["extension"] == ".md"
    assert parsed["extraction_method"] == "native"
    assert "6.0" in parsed["text"]
    assert "Do not overwater" in parsed["text"]


def test_parse_docx_extracts_headings_and_tables():
    buf = BytesIO()
    doc = DocxDocument()
    doc.add_heading("Nutrient Management", level=1)
    doc.add_paragraph("Apply compost before transplanting.")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Nutrient"
    table.cell(0, 1).text = "Symptom"
    table.cell(1, 0).text = "Nitrogen"
    table.cell(1, 1).text = "Yellowing of older lower leaves"
    doc.save(buf)

    structured = parse_document_structured("guide.docx", buf.getvalue())
    assert structured["extraction_method"] == "python-docx"
    assert "# Nutrient Management" in structured["text"]
    assert "Nitrogen | Yellowing of older lower leaves" in structured["text"]


def test_parse_scanned_pdf_uses_ocr_provenance():
    img = Image.new("RGB", (900, 240), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((40, 90), "Tomato Nitrogen Chlorosis Guide", fill="black")
    pdf_buf = BytesIO()
    img.save(pdf_buf, format="PDF")

    structured = parse_document_structured("scanned_tomato.pdf", pdf_buf.getvalue())
    assert structured["extraction_method"] == "tesseract-ocr"
    assert structured["ocr_used"] is True
    assert structured["page_count"] == 1
    assert "Tomato" in structured["text"]


def test_security_upload_validation_rejects_spoofed_pdf_and_traversal():
    assert sanitize_filename("../../evil/../guide.pdf") == "guide.pdf"

    with pytest.raises(ValueError, match="PDF signature"):
        validate_upload_file("fake.pdf", "application/pdf", b"not actually a pdf")

    with pytest.raises(ValueError, match="empty"):
        validate_upload_file("empty.txt", "text/plain", b"")

    assert settings.MAX_UPLOAD_SIZE_MB == 100
    assert settings.max_upload_bytes == 100 * 1024 * 1024


def test_text_cleaning_strips_repeated_headers_and_preserves_units():
    pages = [
        {"page_number": 1, "text": "Ministry of Agriculture Bulletin\nWater tomato 2.5 L/day."},
        {"page_number": 2, "text": "Ministry of Agriculture Bulletin\nSolanum lycopersicum prefers pH 6.5."},
        {"page_number": 3, "text": "Ministry of Agriculture Bulletin\nDo not spray during bloom."},
    ]
    cleaned = strip_repeated_headers_footers(pages)
    for page in cleaned:
        assert "Ministry of Agriculture Bulletin" not in page["text"]

    assert "2.5 L/day" in clean_extracted_text(cleaned[0]["text"])
    assert detect_language("أوراق الطماطم المصابة بالبياض الدقيقي") == "ar"
    assert detect_language("Tomato leaves with powdery mildew") == "en"
    assert "النيتروجين" in normalize_for_search("نقصُ النِّيتْرُوجِين في الطَّمَاطِم")


def test_structure_aware_chunking_keeps_distinct_sections_separate():
    segments = [
        {
            "page_number": 4,
            "extraction_method": "pypdf",
            "ocr_used": False,
            "text": (
                "# Tomato Nitrogen Deficiency\n\n"
                "Older lower leaves turn pale yellow uniformly.\n\n"
                "# Wheat Leaf Rust\n\n"
                "Orange-brown pustules appear on wheat leaves."
            ),
        }
    ]
    chunks = chunk_document_segments(segments, chunk_size=500, overlap=50)
    assert len(chunks) == 2
    assert chunks[0].section_title == "Tomato Nitrogen Deficiency"
    assert "tomato" in chunks[0].crops
    assert chunks[0].page_number == 4
    assert chunks[1].section_title == "Wheat Leaf Rust"
    assert "wheat" in chunks[1].crops
    assert "Orange-brown" not in chunks[0].text
