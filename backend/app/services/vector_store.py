from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchAny,
    MatchValue,
    PayloadSchemaType,
    PointStruct,
    VectorParams,
)

from app.core.config import settings
from app.db.qdrant import qdrant_client
from app.models.document import Document, DocumentChunk
from app.schemas.chat import SearchFilters


class VectorStoreError(RuntimeError):
    """Raised on Qdrant configuration or operation failure."""


class QdrantVectorStore:
    """Qdrant vector indexing, filtered search, and lifecycle cleanup."""

    def __init__(
        self,
        client: QdrantClient | None = None,
        collection_name: str | None = None,
    ) -> None:
        self.client = client or qdrant_client
        self.collection_name = collection_name or settings.QDRANT_COLLECTION

    def ensure_collection(self, vector_size: int) -> None:
        """
        Ensure the Qdrant collection and payload indexes exist without recreating
        existing collections. Validates matching vector dimensionality.
        """
        if vector_size <= 0:
            raise VectorStoreError(f"Invalid vector size: {vector_size}")

        if not self.client.collection_exists(self.collection_name):
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )
            self._ensure_payload_indexes()
            return

        info = self.client.get_collection(self.collection_name)
        vectors_cfg = info.config.params.vectors
        existing_size = getattr(vectors_cfg, "size", None)
        if existing_size is not None and existing_size != vector_size:
            raise VectorStoreError(
                f"Qdrant collection '{self.collection_name}' has dimension {existing_size}, "
                f"but embedding model produced {vector_size}. Re-index into a matching collection."
            )

    def _ensure_payload_indexes(self) -> None:
        indexed_fields = {
            "document_id": PayloadSchemaType.KEYWORD,
            "language": PayloadSchemaType.KEYWORD,
            "crops": PayloadSchemaType.KEYWORD,
            "topics": PayloadSchemaType.KEYWORD,
            "source_type": PayloadSchemaType.KEYWORD,
            "verified_source": PayloadSchemaType.BOOL,
            "geographic_scope": PayloadSchemaType.KEYWORD,
        }
        for field_name, schema_type in indexed_fields.items():
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name=field_name,
                field_schema=schema_type,
            )

    def upsert_document_chunks(
        self,
        document: Document,
        chunks: list[DocumentChunk],
        vectors: list[list[float]],
        batch_size: int = 64,
    ) -> None:
        """Upsert chunk vectors and metadata payloads for an indexed document."""
        if len(chunks) != len(vectors):
            raise VectorStoreError("Chunk count and embedding vector count do not match.")
        if not chunks:
            return

        vector_size = len(vectors[0])
        self.ensure_collection(vector_size)

        points: list[PointStruct] = []
        for chunk, vec in zip(chunks, vectors):
            payload = {
                "document_id": document.id,
                "chunk_id": chunk.id,
                "chunk_index": chunk.chunk_index,
                "source_title": document.title,
                "publisher": document.publisher,
                "publication_date": document.publication_date,
                "source_url": document.source_url,
                "page_number": chunk.page_number,
                "section_title": chunk.section_title,
                "language": chunk.language,
                "crops": chunk.crops,
                "topics": chunk.topics,
                "source_type": document.source_type,
                "verified_source": document.verified_source,
                "geographic_scope": document.geographic_scope,
                "extraction_method": chunk.extraction_method,
                "ocr_used": chunk.ocr_used,
                "content_hash": chunk.content_hash,
                "text": chunk.text,
            }
            points.append(PointStruct(id=chunk.id, vector=vec, payload=payload))

        for start in range(0, len(points), batch_size):
            self.client.upsert(
                collection_name=self.collection_name,
                points=points[start : start + batch_size],
                wait=True,
            )

    def delete_document_vectors(self, document_id: str) -> None:
        """Remove all Qdrant points associated with a document ID."""
        if not self.client.collection_exists(self.collection_name):
            return
        self.client.delete(
            collection_name=self.collection_name,
            points_selector=Filter(
                must=[
                    FieldCondition(
                        key="document_id",
                        match=MatchValue(value=document_id),
                    )
                ]
            ),
            wait=True,
        )

    def search_vectors(
        self,
        query_vector: list[float],
        top_k: int,
        allowed_document_ids: list[str],
        filters: SearchFilters | None = None,
    ) -> list[dict[str, Any]]:
        """Query Qdrant restricted to active indexed documents and optional metadata filters."""
        if not allowed_document_ids:
            return []
        if not self.client.collection_exists(self.collection_name):
            return []

        must_conditions: list[FieldCondition] = [
            FieldCondition(
                key="document_id",
                match=MatchAny(any=allowed_document_ids),
            )
        ]

        if filters:
            if filters.crop:
                must_conditions.append(
                    FieldCondition(
                        key="crops",
                        match=MatchAny(any=[c.strip().lower() for c in filters.crop if c.strip()]),
                    )
                )
            if filters.topic:
                must_conditions.append(
                    FieldCondition(
                        key="topics",
                        match=MatchAny(any=[t.strip().lower() for t in filters.topic if t.strip()]),
                    )
                )
            if filters.language and filters.language not in {"auto", "all"}:
                must_conditions.append(
                    FieldCondition(
                        key="language",
                        match=MatchAny(any=[filters.language, "mixed"]),
                    )
                )
            if filters.source_type:
                must_conditions.append(
                    FieldCondition(
                        key="source_type",
                        match=MatchValue(value=filters.source_type),
                    )
                )
            if filters.verified_only:
                must_conditions.append(
                    FieldCondition(
                        key="verified_source",
                        match=MatchValue(value=True),
                    )
                )
            if filters.geographic_scope:
                must_conditions.append(
                    FieldCondition(
                        key="geographic_scope",
                        match=MatchValue(value=filters.geographic_scope),
                    )
                )

        response = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            query_filter=Filter(must=must_conditions),
            limit=top_k,
            with_payload=True,
        )

        results: list[dict[str, Any]] = []
        for point in response.points:
            payload = point.payload or {}
            results.append(
                {
                    "chunk_id": str(payload.get("chunk_id") or point.id),
                    "document_id": str(payload.get("document_id", "")),
                    "score": float(point.score),
                    "payload": payload,
                }
            )
        return results


vector_store = QdrantVectorStore()
