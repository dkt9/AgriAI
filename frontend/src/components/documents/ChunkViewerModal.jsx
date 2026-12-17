import { useApp } from "../../context/AppContext";
import { BdiText } from "../common/BdiText";
import { SkeletonList } from "../common/Skeleton";

export function ChunkViewerModal({ open, document, chunks, loading, error, onClose }) {
  const { t } = useApp();
  if (!open || !document) return null;

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="chunks-modal-title">
      <div className="modal-card">
        <div className="modal-head">
          <h3 id="chunks-modal-title">
            {t("chunksModalTitle")}: <BdiText text={document.title} /> ({chunks.length})
          </h3>
          <button type="button" className="btn btn-sm" onClick={onClose}>
            {t("close")}
          </button>
        </div>

        <div className="modal-body">
          {loading ? (
            <SkeletonList rows={4} height="74px" />
          ) : error ? (
            <div className="alert-box danger">{error}</div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "0.7rem" }}>
              {chunks.map((chunk) => (
                <article
                  key={chunk.id}
                  style={{
                    padding: "0.75rem",
                    borderRadius: "8px",
                    border: "1px solid var(--border-subtle)",
                    background: "var(--bg-canvas)",
                  }}
                >
                  <div className="badges-row" style={{ marginTop: 0, marginBottom: "0.4rem" }}>
                    <span className="badge neutral">#{chunk.chunk_index + 1}</span>
                    {chunk.page_number != null ? (
                      <span className="badge neutral">
                        {t("pageLabel")} {chunk.page_number}
                      </span>
                    ) : null}
                    {chunk.section_title ? (
                      <span className="badge green">
                        <BdiText text={chunk.section_title} />
                      </span>
                    ) : null}
                    <span className="badge neutral">{chunk.language}</span>
                    {chunk.ocr_used ? <span className="badge amber">{t("ocrBadge")}</span> : null}
                  </div>
                  <div style={{ fontSize: "0.86rem", whiteSpace: "pre-wrap" }}>
                    <BdiText text={chunk.text} />
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
