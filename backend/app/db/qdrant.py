
from qdrant_client import QdrantClient

from app.core.config import settings


qdrant_client = QdrantClient(
    url=settings.QDRANT_URL,
    api_key=settings.QDRANT_API_KEY or None,
    check_compatibility=False,
)


def check_qdrant() -> bool:
    """Verify Qdrant connectivity."""
    qdrant_client.get_collections()
    return True

