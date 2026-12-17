import math
from pathlib import Path
import re

import pytest
from fastapi.testclient import TestClient
from qdrant_client import QdrantClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.postgres import Base, get_db
from app.main import app
from app.services import document_service
from app.services.embedding_service import embedding_service
from app.services.text_cleaner import normalize_for_search
from app.services.vector_store import vector_store


def deterministic_bilingual_vector(text: str, dim: int = 64) -> list[float]:
    """
    Deterministic bag-of-trigrams projection for fast offline unit tests.
    Never used in production; replaced in real integration tests by FastEmbed/Ollama/etc.
    """
    norm = normalize_for_search(text)
    vec = [0.0] * dim
    tokens = re.findall(r"[\w\u0600-\u06FF]+", norm)
    for token in tokens:
        padded = f"^{token}$"
        for i in range(max(1, len(padded) - 2)):
            gram = padded[i : i + 3]
            idx = sum(ord(ch) * (j + 1) for j, ch in enumerate(gram)) % dim
            vec[idx] += 1.0
    mag = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / mag for v in vec]


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Provide an isolated SQLite DB, in-memory Qdrant store, temp upload dir, and deterministic embedder."""
    db_file = tmp_path / "agriai_test.db"
    test_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestSessionLocal = sessionmaker(
        bind=test_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    Base.metadata.create_all(bind=test_engine)

    mem_qdrant = QdrantClient(":memory:")
    monkeypatch.setattr(vector_store, "client", mem_qdrant)
    monkeypatch.setattr(vector_store, "collection_name", "test_agriai_chunks")
    monkeypatch.setattr(document_service, "SessionLocal", TestSessionLocal)
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))

    monkeypatch.setattr(
        embedding_service,
        "embed_documents",
        lambda texts: [deterministic_bilingual_vector(t) for t in texts],
    )
    monkeypatch.setattr(
        embedding_service,
        "embed_query",
        lambda q: deterministic_bilingual_vector(q),
    )

    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, TestSessionLocal, mem_qdrant
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()
