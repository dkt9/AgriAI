import { Eye, RefreshCw, Trash2 } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { formatBytes, formatDate } from "../../utils/formatters";
import { BdiText } from "../common/BdiText";
import { SkeletonList } from "../common/Skeleton";

function StatusBadge({ status, t }) {
  const cls =
    status === "indexed"
      ? "green"
      : status === "failed"
      ? "red"
      : status === "processing"
      ? "amber"
      : "neutral";
  const labelKey =
    status === "indexed"
      ? "statusIndexed"
      : status === "failed"
      ? "statusFailed"
      : status === "processing"
      ? "statusProcessing"
      : "statusUploaded";
  return <span className={`badge ${cls}`}>{t(labelKey)}</span>;
}

export function DocumentTable({
  documents,
  loading,
  filters,
  onFiltersChange,
  onViewChunks,
  onReindex,
  onRequestDelete,
  busyDocId,
}) {
  const { language, t } = useApp();

  return (
    <section className="panel card-section">
      <div style={{ display: "flex", flexWrap: "wrap", gap: "0.55rem", marginBottom: "0.85rem" }}>
        <input
          type="search"
          className="input"
          style={{ flex: "1 1 220px" }}
          placeholder={t("searchDocsPlaceholder")}
          value={filters.query}
          onChange={(e) => onFiltersChange({ ...filters, query: e.target.value })}
        />
        <select
          className="select"
          value={filters.status}
          onChange={(e) => onFiltersChange({ ...filters, status: e.target.value })}
        >
          <option value="">{t("statusAll")}</option>
          <option value="uploaded">{t("statusUploaded")}</option>
          <option value="processing">{t("statusProcessing")}</option>
          <option value="indexed">{t("statusIndexed")}</option>
          <option value="failed">{t("statusFailed")}</option>
        </select>
        <select
          className="select"
          value={filters.language}
          onChange={(e) => onFiltersChange({ ...filters, language: e.target.value })}
        >
          <option value="">{t("filterAllLanguages")}</option>
          <option value="ar">ar</option>
          <option value="en">en</option>
          <option value="mixed">mixed</option>
        </select>
        <label style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem", fontSize: "0.85rem" }}>
          <input
            type="checkbox"
            checked={filters.verifiedOnly}
            onChange={(e) => onFiltersChange({ ...filters, verifiedOnly: e.target.checked })}
          />
          <span>{t("filterVerifiedOnly")}</span>
        </label>
      </div>

      {loading ? (
        <SkeletonList rows={4} height="56px" />
      ) : documents.length === 0 ? (
        <p style={{ color: "var(--text-muted)", margin: "1rem 0" }}>{t("noDocs")}</p>
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>{t("colDocument")}</th>
                <th>{t("colMetadata")}</th>
                <th>{t("colStatus")}</th>
                <th>{t("colStats")}</th>
                <th>{t("colActions")}</th>
              </tr>
            </thead>
            <tbody>
              {documents.map((doc) => (
                <tr key={doc.id}>
                  <td>
                    <div style={{ fontWeight: 700 }}>
                      <BdiText text={doc.title} />
                    </div>
                    <div style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>
                      <bdi dir="ltr">{doc.filename}</bdi> · {formatBytes(doc.file_size_bytes)}
                    </div>
                    <div style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
                      {formatDate(doc.created_at, language)}
                    </div>
                  </td>

                  <td>
                    <div className="badges-row" style={{ marginTop: 0 }}>
                      <span className={`badge ${doc.verified_source ? "green" : "amber"}`}>
                        {doc.verified_source ? t("verifiedBadge") : t("unverifiedBadge")}
                      </span>
                      <span className="badge neutral">{doc.language}</span>
                      {(doc.crops || []).map((c) => (
                        <span key={c} className="badge neutral">
                          {c}
                        </span>
                      ))}
                    </div>
                    {doc.publisher ? (
                      <div style={{ fontSize: "0.78rem", color: "var(--text-secondary)", marginTop: "0.25rem" }}>
                        <BdiText text={doc.publisher} />
                      </div>
                    ) : null}
                  </td>

                  <td>
                    <StatusBadge status={doc.status} t={t} />
                    {doc.failure_reason ? (
                      <div style={{ color: "var(--accent-danger)", fontSize: "0.76rem", marginTop: "0.3rem", maxWidth: "220px" }}>
                        {doc.failure_reason}
                      </div>
                    ) : null}
                  </td>

                  <td>
                    <div>{doc.chunk_count} chunks</div>
                    {doc.extraction_method ? (
                      <div style={{ fontSize: "0.76rem", color: "var(--text-muted)" }}>
                        <bdi dir="ltr">{doc.extraction_method}</bdi>
                        {doc.ocr_used ? ` · ${t("ocrBadge")}` : ""}
                      </div>
                    ) : null}
                  </td>

                  <td>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: "0.35rem" }}>
                      <button
                        type="button"
                        className="btn btn-sm"
                        disabled={doc.chunk_count === 0}
                        onClick={() => onViewChunks(doc)}
                      >
                        <Eye size={13} />
                        <span>{t("viewChunks")}</span>
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm"
                        disabled={busyDocId === doc.id}
                        onClick={() => onReindex(doc.id)}
                      >
                        <RefreshCw size={13} />
                        <span>{t("reindex")}</span>
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm btn-danger"
                        disabled={busyDocId === doc.id}
                        onClick={() => onRequestDelete(doc)}
                      >
                        <Trash2 size={13} />
                        <span>{t("deleteDoc")}</span>
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
