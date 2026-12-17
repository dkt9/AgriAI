import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";

function jsonResponse(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("AgriAI Integrated Frontend", () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();

    vi.stubGlobal(
      "fetch",
      vi.fn(async (url, init) => {
        const u = String(url);
        if (u.endsWith("/api/health/ready")) {
          return jsonResponse({
            status: "healthy",
            postgresql: { status: "connected", detail: null },
            qdrant: { status: "connected", detail: null },
            embeddings: { status: "ready", detail: "fastembed" },
            llm: { status: "fallback", detail: "extractive mode" },
          });
        }
        if (u.endsWith("/api/config/metadata")) {
          return jsonResponse({
            app_name: "AgriAI",
            supported_extensions: [".docx", ".md", ".pdf", ".txt"],
            max_upload_size_mb: 100,
            source_types: [
              { value: "extension_guide", label_en: "Extension Guide", label_ar: "دليل إرشادي" },
            ],
            categories: ["plant_diseases", "nutrient_deficiency"],
            embedding_provider: "fastembed",
            embedding_model: "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
            reranker_provider: "lexical",
            llm_provider: "extractive",
            llm_model: null,
            admin_auth_required: false,
          });
        }
        if (u.endsWith("/api/conversations") && (!init || init.method === undefined)) {
          return jsonResponse({ items: [], total: 0 });
        }
        if (u.endsWith("/api/documents") && (!init || init.method === undefined)) {
          return jsonResponse({
            items: [
              {
                id: "doc-1",
                filename: "tomato.md",
                extension: ".md",
                file_size_bytes: 512,
                content_hash: "abc",
                title: "Tomato Extension Guide",
                publisher: "Extension Service",
                source_type: "extension_guide",
                verified_source: true,
                language: "en",
                crops: ["tomato"],
                topics: ["nutrient_deficiency"],
                status: "indexed",
                chunk_count: 2,
                extraction_method: "native",
                ocr_used: false,
                created_at: "2026-12-13T12:00:00Z",
                updated_at: "2026-12-13T12:00:00Z",
              },
            ],
            total: 1,
          });
        }
        if (u.endsWith("/api/chat") && init?.method === "POST") {
          const payload = JSON.parse(init.body);
          if (payload.question.includes("fail")) {
            return jsonResponse({ detail: "Simulated network failure" }, 503);
          }
          if (payload.question.includes("unknown")) {
            return jsonResponse({
              conversation_id: "conv-1",
              message_id: "msg-2",
              answer: "Insufficient evidence in indexed agricultural sources.",
              language: "en",
              insufficient_evidence: true,
              generation_mode: "insufficient_evidence",
              sources: [],
              clarifying_questions: ["Which crop variety is affected?"],
              safety_notice: null,
            });
          }
          return jsonResponse({
            conversation_id: "conv-1",
            message_id: "msg-1",
            answer: "Yellowing of lower tomato leaves often indicates nitrogen deficiency [S1].",
            language: "en",
            insufficient_evidence: false,
            generation_mode: "extractive",
            sources: [
              {
                citation_id: "S1",
                document_id: "doc-1",
                chunk_id: "chunk-1",
                title: "Tomato Extension Guide",
                publisher: "Extension Service",
                page: 2,
                section: "Nitrogen Deficiency",
                excerpt: "Older lower leaves turn uniformly yellow.",
                source_type: "extension_guide",
                verified_source: true,
                extraction_method: "pypdf",
                ocr_used: false,
                score: 0.91,
              },
            ],
            clarifying_questions: [],
            safety_notice: "Agricultural caution: verify with a qualified agronomist.",
          });
        }
        return jsonResponse({});
      })
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders chat shell, sends question, displays grounded answer and expandable source card", async () => {
    render(<App />);

    expect(await screen.findByText("Ask an Agricultural Question")).toBeInTheDocument();

    const textarea = screen.getByRole("textbox");
    fireEvent.change(textarea, { target: { value: "Why are tomato leaves turning yellow?" } });
    fireEvent.click(screen.getByRole("button", { name: /send/i }));

    expect(await screen.findByText(/Yellowing of lower tomato leaves/)).toBeInTheDocument();
    expect(screen.getByText("Tomato Extension Guide")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /view excerpt/i }));
    expect(screen.getByText(/Older lower leaves turn uniformly yellow/)).toBeInTheDocument();
  });

  it("preserves user question and exposes retry on failed request", async () => {
    render(<App />);

    const textarea = screen.getByRole("textbox");
    fireEvent.change(textarea, { target: { value: "Please fail this request" } });
    fireEvent.click(screen.getByRole("button", { name: /send/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Simulated network failure");
    expect(textarea).toHaveValue("Please fail this request");
    expect(screen.getByRole("button", { name: /retry/i })).toBeInTheDocument();
  });

  it("switches to Arabic RTL and navigates to Knowledge Base and Settings", async () => {
    render(<App />);

    fireEvent.click(screen.getByRole("button", { name: "العربية" }));
    expect(document.documentElement.dir).toBe("rtl");
    expect(document.documentElement.lang).toBe("ar");

    fireEvent.click(screen.getByRole("button", { name: /قاعدة المعرفة/i }));
    expect(await screen.findByText("Tomato Extension Guide")).toBeInTheDocument();
    expect(screen.getAllByText("مفهرس").length).toBeGreaterThanOrEqual(2);

    fireEvent.click(screen.getByRole("button", { name: /الإعدادات والنظام/i }));
    expect(await screen.findByText(/PostgreSQL/)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getAllByText(/fastembed/i).length).toBeGreaterThan(0);
    });
  });

  it("displays insufficient evidence notice and clarifying questions without fake sources", async () => {
    render(<App />);

    const textarea = screen.getByRole("textbox");
    fireEvent.change(textarea, { target: { value: "Ask an unknown crop tariff question" } });
    fireEvent.click(screen.getByRole("button", { name: /send/i }));

    expect(await screen.findByText("Insufficient Evidence in Knowledge Base")).toBeInTheDocument();
    expect(screen.getByText("Which crop variety is affected?")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: /sources/i })).not.toBeInTheDocument();
  });

  it("displays 100 MB upload limit and rejects oversized files before upload", async () => {
    render(<App />);

    fireEvent.click(screen.getByRole("button", { name: /knowledge base/i }));
    expect(await screen.findByText(/100 MB/)).toBeInTheDocument();

    const fileInput = screen.getByLabelText(/choose document/i);
    const oversizedFile = new File(["x"], "huge.pdf", { type: "application/pdf" });
    Object.defineProperty(oversizedFile, "size", { value: 101 * 1024 * 1024 });

    fireEvent.change(fileInput, { target: { files: [oversizedFile] } });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "File exceeds maximum allowed size of 100 MB."
    );
  });
});
