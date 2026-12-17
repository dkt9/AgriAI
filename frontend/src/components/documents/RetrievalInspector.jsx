import { useState } from "react";
import { Search } from "lucide-react";
import { searchKnowledgeBase } from "../../api/documents";
import { useApp } from "../../context/AppContext";
import { BdiText } from "../common/BdiText";

export function RetrievalInspector() {
  const { t } = useApp();
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!query.trim() || loading) return;
    setLoading(true);
    setError(null);
    try {
      const data = await searchKnowledgeBase({
        query: query.trim(),
        top_k: 5,
        use_reranker: true,
      });
      setResult(data);
    } catch (err) {
      setError(err.message || "Search failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="panel card-section" style={{ marginTop: "1rem" }}>
      <h2>{t("inspectorTitle")}</h2>
      <p style={{ margin: "0 0 0.75rem", fontSize: "0.86rem", color: "var(--text-secondary)" }}>
        {t("inspectorSubtitle")}
      </p>

      <form onSubmit={handleSearch} style={{ display: "flex", gap: "0.55rem", flexWrap: "wrap" }}>
        <input
          type="text"
          className="input"
          style={{ flex: 1 }}
          placeholder={t("inspectorPlaceholder")}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <button type="submit" className="btn btn-primary" disabled={loading || !query.trim()}>
          <Search size={15} />
          <span>{t("inspectorBtn")}</span>
        </button>
      </form>

      {error ? (
        <div className="alert-box danger" role="alert">
          {error}
        </div>
      ) : null}

      {result ? (
        <div style={{ marginTop: "0.85rem" }}>
          <div className="badges-row" style={{ marginBottom: "0.65rem" }}>
            <span className="badge neutral">Hits: {result.total_hits}</span>
            <span className="badge neutral">Lang: {result.detected_language}</span>
            <span className={`badge ${result.semantic_available ? "green" : "amber"}`}>
              Semantic: {result.semantic_available ? "Active" : "Keyword Fallback"}
            </span>
            <span className="badge neutral">Reranker: {result.reranker_used}</span>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: "0.6rem" }}>
            {result.hits.map((hit) => (
              <div key={hit.chunk_id} className="source-card">
                <div className="source-card-head">
                  <div className="source-title">
                    <BdiText text={hit.title} />
                    {hit.section_title ? ` — ${hit.section_title}` : ""}
                  </div>
                  <div className="badges-row" style={{ marginTop: 0 }}>
                    {hit.retrieval_methods.map((m) => (
                      <span key={m} className="badge green">
                        {m}
                      </span>
                    ))}
                    <span className="badge neutral">Final: {hit.final_score.toFixed(3)}</span>
                    {hit.semantic_score != null ? (
                      <span className="badge neutral">Sem: {hit.semantic_score.toFixed(3)}</span>
                    ) : null}
                    {hit.keyword_score != null ? (
                      <span className="badge neutral">KW: {hit.keyword_score.toFixed(3)}</span>
                    ) : null}
                  </div>
                </div>
                <div className="source-excerpt" style={{ marginTop: "0.35rem" }}>
                  <BdiText text={hit.text.slice(0, 400)} />
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : null}
    </section>
  );
}
