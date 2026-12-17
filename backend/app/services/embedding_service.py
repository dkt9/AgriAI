from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import time
from typing import Iterable

import httpx

from app.core.config import settings
from app.core.logging import logger


class EmbeddingError(RuntimeError):
    """Raised when embedding generation fails or provider is misconfigured."""


class EmbeddingService:
    """Configurable text embedding service supporting local FastEmbed, Ollama, OpenAI-compatible, and Gemini."""

    def __init__(
        self,
        provider: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        api_key: str | None = None,
        batch_size: int | None = None,
        timeout: float | None = None,
    ) -> None:
        self.provider = (provider or settings.EMBEDDING_PROVIDER).strip().lower()
        self.model = (model or settings.EMBEDDING_MODEL).strip()
        self.base_url = (base_url or settings.EMBEDDING_BASE_URL).rstrip("/")
        self.api_key = api_key if api_key is not None else settings.EMBEDDING_API_KEY
        self.batch_size = max(1, batch_size or settings.EMBEDDING_BATCH_SIZE)
        self.timeout = timeout or settings.EMBEDDING_TIMEOUT_SECONDS

    def check_readiness(self) -> tuple[bool, str]:
        """Report whether the configured embedding provider can run without triggering heavy downloads."""
        if self.provider == "fastembed":
            try:
                import fastembed  # noqa: F401
                return True, f"fastembed ({self.model})"
            except ImportError:
                return False, "fastembed package not installed"
        if self.provider == "ollama":
            return bool(self.base_url and self.model), f"ollama ({self.model})"
        if self.provider in {"openai", "openai_compatible"}:
            if not self.api_key and "localhost" not in self.base_url and "127.0.0.1" not in self.base_url:
                return False, "EMBEDDING_API_KEY is not configured"
            return True, f"{self.provider} ({self.model})"
        if self.provider == "gemini":
            if not (self.api_key or settings.LLM_API_KEY):
                return False, "EMBEDDING_API_KEY is not configured"
            return True, f"gemini ({self.model})"
        return False, f"Unsupported embedding provider: {self.provider}"

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Generate embedding vectors for document passages in batches."""
        if not texts:
            return []
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            vectors.extend(self._embed_batch(batch, is_query=False))
        return vectors

    def embed_query(self, query: str) -> list[float]:
        """Generate an embedding vector for a search query in the document vector space."""
        cleaned = query.strip()
        if not cleaned:
            raise EmbeddingError("Query text for embedding must not be empty.")
        vectors = self._embed_batch([cleaned], is_query=True)
        if not vectors:
            raise EmbeddingError("Embedding provider returned no query vector.")
        return vectors[0]

    def _embed_batch(self, texts: list[str], *, is_query: bool) -> list[list[float]]:
        if self.provider == "fastembed":
            return self._embed_fastembed(texts, is_query=is_query)
        if self.provider == "ollama":
            return self._embed_ollama(texts, is_query=is_query)
        if self.provider in {"openai", "openai_compatible"}:
            return self._embed_openai_compatible(texts)
        if self.provider == "gemini":
            return self._embed_gemini(texts, is_query=is_query)
        raise EmbeddingError(f"Unsupported embedding provider: {self.provider}")

    def _embed_fastembed(self, texts: list[str], *, is_query: bool) -> list[list[float]]:
        try:
            model = _get_fastembed_model(self.model)
            if is_query and hasattr(model, "query_embed"):
                raw_vectors: Iterable = model.query_embed(texts)
            elif not is_query and hasattr(model, "passage_embed"):
                raw_vectors = model.passage_embed(texts)
            else:
                raw_vectors = model.embed(texts)
            return [list(map(float, vec)) for vec in raw_vectors]
        except Exception as exc:
            logger.exception("FastEmbed embedding failed for model %s", self.model)
            raise EmbeddingError(f"Local FastEmbed embedding failed: {exc}") from exc

    def _embed_ollama(self, texts: list[str], *, is_query: bool) -> list[list[float]]:
        formatted = texts
        if "e5" in self.model.lower():
            prefix = "query: " if is_query else "passage: "
            formatted = [f"{prefix}{t}" for t in texts]
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(
                    f"{self.base_url}/api/embed",
                    json={"model": self.model, "input": formatted},
                )
                resp.raise_for_status()
                data = resp.json()
                embeddings = data.get("embeddings")
                if not embeddings:
                    raise EmbeddingError("Ollama /api/embed returned no embeddings.")
                return [[float(x) for x in vec] for vec in embeddings]
        except httpx.HTTPError as exc:
            raise EmbeddingError(f"Ollama embedding request failed: {exc}") from exc

    def _embed_openai_compatible(self, texts: list[str]) -> list[list[float]]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        endpoint = self.base_url
        if not endpoint.endswith("/v1"):
            endpoint = f"{endpoint}/v1"
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(
                    f"{endpoint}/embeddings",
                    headers=headers,
                    json={"model": self.model, "input": texts},
                )
                resp.raise_for_status()
                payload = resp.json()
                items = sorted(payload.get("data", []), key=lambda item: item.get("index", 0))
                return [[float(x) for x in item["embedding"]] for item in items]
        except (httpx.HTTPError, KeyError, TypeError) as exc:
            raise EmbeddingError(f"OpenAI-compatible embedding request failed: {exc}") from exc

    def _embed_gemini(self, texts: list[str], *, is_query: bool) -> list[list[float]]:
        api_key = self.api_key or settings.LLM_API_KEY
        if not api_key:
            raise EmbeddingError("EMBEDDING_API_KEY is required for Gemini embeddings.")
        model_name = self.model if self.model.startswith("models/") else f"models/{self.model}"
        task_type = "RETRIEVAL_QUERY" if is_query else "RETRIEVAL_DOCUMENT"
        url = f"https://generativelanguage.googleapis.com/v1beta/{model_name}:embedContent"
        headers = {
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
        }

        def embed_single(client: httpx.Client, text: str) -> list[float]:
            last_exc: Exception | None = None
            for attempt in range(3):
                try:
                    resp = client.post(
                        url,
                        headers=headers,
                        json={
                            "model": model_name,
                            "content": {"parts": [{"text": text}]},
                            "taskType": task_type,
                        },
                    )
                    if getattr(resp, "status_code", 200) in {429, 500, 502, 503, 504} and attempt < 2:
                        time.sleep(0.6 * (attempt + 1))
                        continue
                    resp.raise_for_status()
                    data = resp.json()
                    values = (data.get("embedding") or {}).get("values")
                    if not values:
                        raise EmbeddingError("Gemini embedContent returned no embedding values.")
                    return [float(x) for x in values]
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    last_exc = exc
                    if attempt < 2:
                        time.sleep(0.6 * (attempt + 1))
                        continue
                    raise
            if last_exc is not None:
                raise last_exc
            raise EmbeddingError("Gemini embedding failed after retries.")

        try:
            with httpx.Client(timeout=self.timeout) as client:
                if len(texts) == 1:
                    return [embed_single(client, texts[0])]
                workers = min(6, len(texts))
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    return list(pool.map(lambda t: embed_single(client, t), texts))
        except (httpx.HTTPError, KeyError, TypeError) as exc:
            raise EmbeddingError(f"Gemini embedding request failed: {exc}") from exc


@lru_cache(maxsize=2)
def _get_fastembed_model(model_name: str):
    from fastembed import TextEmbedding

    return TextEmbedding(model_name=model_name)


embedding_service = EmbeddingService()
