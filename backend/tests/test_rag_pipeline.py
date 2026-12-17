from app.core.config import settings
from app.services.llm_service import LLMResult, llm_service


SAMPLE_GUIDE = (
    "# Tomato Nitrogen Deficiency\n\n"
    "Uniform yellowing (chlorosis) starting on the older lower leaves of tomato plants "
    "commonly indicates nitrogen deficiency. Perform a soil test before applying fertilizer.\n\n"
    "# Tomato Early Blight\n\n"
    "Early blight caused by Alternaria solani produces dark brown spots with concentric rings "
    "on lower leaves. Remove infected leaves and check local extension fungicide labels.\n\n"
    "# اصفرار أوراق الطماطم ونقص النيتروجين\n\n"
    "يظهر نقص النيتروجين في الطماطم عادةً على شكل اصفرار متجانس يبدأ في الأوراق السفلية المسنة "
    "مع ضعف عام في النمو الخضري. يُنصح بفحص التربة والري قبل التسميد."
).encode("utf-8")


def test_legacy_routes_preserved(isolated_env):
    client, _, _ = isolated_env

    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "online"

    r_empty = client.post(
        "/documents/parse",
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert r_empty.status_code == 400
    assert r_empty.json()["detail"] == "The uploaded file is empty."

    r_parse = client.post(
        "/documents/parse",
        files={"file": ("notes.txt", b"Soil pH 6.5 for tomato", "text/plain")},
    )
    assert r_parse.status_code == 200
    assert r_parse.json()["document"]["extraction_method"] == "native"


def test_document_ingestion_deduplication_chunks_search_and_delete(isolated_env):
    client, _, mem_qdrant = isolated_env

    upload_resp = client.post(
        "/api/documents?sync=true",
        files={"file": ("tomato_guide.md", SAMPLE_GUIDE, "text/markdown")},
        data={
            "title": "Tomato Production Extension Guide",
            "publisher": "Agri Extension Service",
            "source_type": "extension_guide",
            "verified_source": "true",
            "geographic_scope": "Yemen Highlands",
        },
    )
    assert upload_resp.status_code == 201
    payload = upload_resp.json()
    assert payload["deduplicated"] is False
    doc = payload["document"]
    doc_id = doc["id"]
    assert doc["status"] == "indexed"
    assert doc["chunk_count"] >= 3
    assert doc["verified_source"] is True

    # Deduplication on identical upload
    dup_resp = client.post(
        "/api/documents?sync=true",
        files={"file": ("tomato_guide_copy.md", SAMPLE_GUIDE, "text/markdown")},
    )
    assert dup_resp.status_code == 201
    assert dup_resp.json()["deduplicated"] is True
    assert dup_resp.json()["document"]["id"] == doc_id

    # Chunks endpoint
    chunks_resp = client.get(f"/api/documents/{doc_id}/chunks")
    assert chunks_resp.status_code == 200
    assert chunks_resp.json()["total"] == doc["chunk_count"]

    # Hybrid search (English + Arabic)
    search_en = client.post(
        "/api/search",
        json={"query": "Why are tomato lower leaves turning yellow?", "top_k": 3},
    )
    assert search_en.status_code == 200
    hits_en = search_en.json()["hits"]
    assert len(hits_en) >= 1
    assert "semantic" in hits_en[0]["retrieval_methods"]
    assert "keyword" in hits_en[0]["retrieval_methods"]

    search_ar = client.post(
        "/api/search",
        json={"query": "أسباب اصفرار أوراق الطماطم السفلية", "top_k": 3},
    )
    assert search_ar.status_code == 200
    assert len(search_ar.json()["hits"]) >= 1

    # Reindex preserves ID and replaces vectors cleanly
    reindex_resp = client.post(f"/api/documents/{doc_id}/reindex?sync=true")
    assert reindex_resp.status_code == 200
    assert reindex_resp.json()["document"]["status"] == "indexed"

    # Delete removes both Postgres doc and Qdrant points
    del_resp = client.delete(f"/api/documents/{doc_id}")
    assert del_resp.status_code == 200
    assert client.get(f"/api/documents/{doc_id}").status_code == 404
    remaining = mem_qdrant.scroll("test_agriai_chunks", limit=10)[0]
    assert remaining == []


def test_rag_chat_citations_insufficient_evidence_conversations_and_feedback(
    isolated_env, monkeypatch
):
    client, _, _ = isolated_env

    # Index sample guide
    client.post(
        "/api/documents?sync=true",
        files={"file": ("tomato_guide.md", SAMPLE_GUIDE, "text/markdown")},
        data={
            "title": "Tomato Production Extension Guide",
            "publisher": "Agri Extension Service",
            "source_type": "extension_guide",
            "verified_source": "true",
        },
    )

    # Mock LLM returning valid citation [S1, S2] plus an invalid hallucinated tag [S99]
    monkeypatch.setattr(
        llm_service,
        "generate",
        lambda system_prompt, user_prompt, history=None: LLMResult(
            text=(
                "Yellowing of older lower tomato leaves can indicate nitrogen deficiency [S1, S2], "
                "though field inspection is needed [S99]."
            ),
            generation_mode="mocked:test-llm",
        ),
    )

    chat_resp = client.post(
        "/api/chat",
        json={"question": "Why are my tomato lower leaves yellow?", "language": "en"},
    )
    assert chat_resp.status_code == 200
    chat_data = chat_resp.json()
    assert chat_data["insufficient_evidence"] is False
    assert "[S1]" in chat_data["answer"]
    assert "[S99]" not in chat_data["answer"]
    assert len(chat_data["sources"]) >= 1
    assert chat_data["sources"][0]["title"] == "Tomato Production Extension Guide"
    assert chat_data["safety_notice"] is not None

    conv_id = chat_data["conversation_id"]
    msg_id = chat_data["message_id"]

    # Feedback
    fb_resp = client.post(
        "/api/feedback",
        json={"message_id": msg_id, "helpful": True, "comment": "Clear source."},
    )
    assert fb_resp.status_code == 201
    assert fb_resp.json()["helpful"] is True

    # Insufficient evidence check when topic is absent from knowledge base
    monkeypatch.setattr(settings, "MIN_EVIDENCE_SCORE", 0.99)
    insuff_resp = client.post(
        "/api/chat",
        json={
            "question": "What is the exact export tariff on coffee beans in 2026?",
            "conversation_id": conv_id,
            "language": "en",
        },
    )
    assert insuff_resp.status_code == 200
    insuff_data = insuff_resp.json()
    assert insuff_data["insufficient_evidence"] is True
    assert insuff_data["sources"] == []
    assert len(insuff_data["clarifying_questions"]) >= 2

    # Conversation history persistence & deletion
    conv_list = client.get("/api/conversations")
    assert conv_list.status_code == 200
    assert conv_list.json()["total"] == 1
    assert conv_list.json()["items"][0]["message_count"] == 4

    conv_detail = client.get(f"/api/conversations/{conv_id}")
    assert conv_detail.status_code == 200
    assert len(conv_detail.json()["messages"]) == 4

    del_conv = client.delete(f"/api/conversations/{conv_id}")
    assert del_conv.status_code == 200
    assert client.get(f"/api/conversations/{conv_id}").status_code == 404


def test_optional_admin_api_key_protection(isolated_env, monkeypatch):
    client, _, _ = isolated_env
    monkeypatch.setattr(settings, "ADMIN_API_KEY", "secret-admin-token")

    unauth = client.post(
        "/api/documents?sync=true",
        files={"file": ("note.txt", b"Soil organic matter improves retention.", "text/plain")},
    )
    assert unauth.status_code == 401

    auth = client.post(
        "/api/documents?sync=true",
        headers={"X-Admin-Key": "secret-admin-token"},
        files={"file": ("note.txt", b"Soil organic matter improves retention.", "text/plain")},
    )
    assert auth.status_code == 201


def test_gemini_embedding_and_llm_providers_use_header_auth(monkeypatch):
    from app.services.embedding_service import EmbeddingService
    from app.services.llm_service import LLMService

    captured_requests = []

    class FakeResponse:
        def __init__(self, payload):
            self._payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url, headers=None, json=None):
            captured_requests.append((url, headers, json))
            if url.endswith(":embedContent"):
                return FakeResponse({"embedding": {"values": [0.1, 0.2, 0.3]}})
            return FakeResponse(
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {"text": "internal thinking", "thought": True},
                                    {"text": "Grounded answer [S1]."},
                                ]
                            }
                        }
                    ]
                }
            )

    monkeypatch.setattr("app.services.embedding_service.httpx.Client", FakeClient)
    monkeypatch.setattr("app.services.llm_service.httpx.Client", FakeClient)

    emb = EmbeddingService(provider="gemini", model="gemini-embedding-001", api_key="test-key")
    vecs = emb.embed_documents(["Tomato chlorosis"])
    assert vecs == [[0.1, 0.2, 0.3]]

    llm = LLMService(provider="gemini", model="gemini-3.5-flash", api_key="test-key")
    res = llm.generate("system", "user")
    assert res.text == "Grounded answer [S1]."
    assert res.generation_mode == "gemini:gemini-3.5-flash"

    assert len(captured_requests) == 2
    for url, headers, _ in captured_requests:
        assert "key=" not in url
        assert headers["x-goog-api-key"] == "test-key"


def test_upload_limit_100mb_metadata_and_bounded_rejection(isolated_env, monkeypatch):
    client, _, _ = isolated_env

    meta_resp = client.get("/api/config/metadata")
    assert meta_resp.status_code == 200
    assert meta_resp.json()["max_upload_size_mb"] == 100

    # Temporarily lower byte limit via monkeypatch to verify bounded streaming rejection cleanly
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_MB", 1)
    oversized = b"a" * (1024 * 1024 + 10)
    resp = client.post(
        "/api/documents?sync=true",
        files={"file": ("too_big.txt", oversized, "text/plain")},
    )
    assert resp.status_code == 400
    assert "1 MB" in resp.json()["detail"]


def test_gemini_llm_falls_back_on_503(monkeypatch):
    from app.services.llm_service import LLMService

    class FakeResp:
        def __init__(self, status_code, payload, url):
            self.status_code = status_code
            self._payload = payload
            self.request = type("Req", (), {"url": url})()

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(f"HTTP {self.status_code}")

        def json(self):
            return self._payload

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url, headers=None, json=None):
            if "gemini-3.5-flash-lite" in url:
                return FakeResp(503, {"error": "unavailable"}, url)
            return FakeResp(
                200,
                {"candidates": [{"content": {"parts": [{"text": "Fallback ok [S1]."}]}}]},
                url,
            )

    monkeypatch.setattr("app.services.llm_service.httpx.Client", FakeClient)
    monkeypatch.setattr("app.services.llm_service.time.sleep", lambda _s: None)

    llm = LLMService(provider="gemini", model="gemini-3.5-flash-lite", api_key="test-key")
    res = llm.generate("system", "user")
    assert res.text == "Fallback ok [S1]."
    assert res.generation_mode == "gemini:gemini-flash-lite-latest"
