import hashlib
import hmac
import io
import os
import re
import zipfile
from pathlib import Path

from fastapi import Header, HTTPException, UploadFile, status

from app.core.config import settings


ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}

ALLOWED_MIME_TYPES = {
    ".pdf": {"application/pdf", "application/x-pdf", "application/octet-stream"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "application/octet-stream",
    },
    ".txt": {"text/plain", "application/octet-stream"},
    ".md": {"text/markdown", "text/x-markdown", "text/plain", "application/octet-stream"},
}


def sanitize_filename(filename: str) -> str:
    """Strip directory traversal components and unsafe characters from an upload filename."""
    base = os.path.basename(filename or "").strip()
    if not base:
        raise ValueError("Filename is required.")
    sanitized = re.sub(r"[^\w\s\.\-\(\)\u0600-\u06FF]+", "_", base)
    sanitized = re.sub(r"\s+", " ", sanitized).strip()
    if not sanitized or sanitized in {".", ".."}:
        raise ValueError("Invalid filename.")
    return sanitized


def compute_sha256(content: bytes) -> str:
    """Compute SHA-256 hex digest of raw file bytes."""
    return hashlib.sha256(content).hexdigest()


async def read_upload_bounded(file: UploadFile, chunk_size: int = 1024 * 1024) -> bytes:
    """
    Stream an uploaded file in chunks while enforcing MAX_UPLOAD_SIZE_MB before
    buffering oversized files into memory.
    """
    max_bytes = settings.max_upload_bytes
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise ValueError(
                f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB."
            )
        chunks.append(chunk)
    return b"".join(chunks)


def validate_upload_file(filename: str, content_type: str | None, content: bytes) -> tuple[str, str]:
    """
    Validate filename, file size, extension, MIME hint, and binary/text magic signatures.

    Returns (sanitized_filename, normalized_extension).
    """
    safe_name = sanitize_filename(filename)
    extension = Path(safe_name).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file format: {extension or 'unknown'}")

    if not content:
        raise ValueError("The uploaded file is empty.")

    if len(content) > settings.max_upload_bytes:
        raise ValueError(
            f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB."
        )

    if content_type:
        normalized_mime = content_type.split(";")[0].strip().lower()
        if normalized_mime and normalized_mime not in ALLOWED_MIME_TYPES[extension]:
            raise ValueError(
                f"MIME type '{normalized_mime}' is not valid for {extension} files."
            )

    _verify_file_signature(extension, content)
    return safe_name, extension


def _verify_file_signature(extension: str, content: bytes) -> None:
    """Inspect magic bytes / container structure rather than trusting filename alone."""
    if extension == ".pdf":
        # Allow minor leading whitespace/BOM before %PDF- header
        header = content[:1024].lstrip()
        if not header.startswith(b"%PDF-"):
            raise ValueError("File content does not match a valid PDF signature.")
    elif extension == ".docx":
        if not content.startswith(b"PK\x03\x04"):
            raise ValueError("File content does not match a valid DOCX archive signature.")
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                names = set(zf.namelist())
                if "[Content_Types].xml" not in names and "word/document.xml" not in names:
                    raise ValueError("ZIP archive does not contain valid DOCX structure.")
        except zipfile.BadZipFile as exc:
            raise ValueError("Uploaded DOCX file is corrupted or invalid.") from exc
    else:
        if b"\x00" in content[:4096]:
            raise ValueError(f"Binary null bytes detected in text {extension} file.")
        try:
            content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Text file must be valid UTF-8 encoded text.") from exc


def require_admin_access(x_admin_key: str | None = Header(default=None, alias="X-Admin-Key")) -> None:
    """
    Enforce optional admin API key protection when ADMIN_API_KEY is configured.

    When ADMIN_API_KEY is unset/empty (local dev default), requests are permitted.
    """
    configured_key = (settings.ADMIN_API_KEY or "").strip()
    if not configured_key:
        return
    if not x_admin_key or not hmac.compare_digest(x_admin_key.strip(), configured_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid X-Admin-Key header is required for document management operations.",
        )
