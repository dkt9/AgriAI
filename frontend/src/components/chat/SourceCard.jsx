import { useState } from "react";
import { BookOpen, CheckCircle2, ChevronDown, ChevronUp, ExternalLink, FileWarning, ScanText } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { BdiText } from "../common/BdiText";

export function SourceCard({ source }) {
  const [expanded, setExpanded] = useState(false);
  const { t } = useApp();

  if (!source || !source.document_id || !source.chunk_id) {
    return null;
  }

  return (
    <article className="source-card">
      <div className="source-card-head">
        <div>
          <div className="source-title">
            {source.citation_id ? (
              <span className="citation-badge">[{source.citation_id}]</span>
            ) : null}
            <BdiText text={source.title} />
          </div>
          {source.publisher ? (
            <div style={{ color: "var(--text-secondary)", fontSize: "0.8rem" }}>
              <BdiText text={source.publisher} />
              {source.publication_date ? ` (${source.publication_date})` : ""}
            </div>
          ) : null}
        </div>

        {source.source_url ? (
          <a
            href={source.source_url}
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-sm"
            aria-label={source.title}
          >
            <ExternalLink size={13} />
          </a>
        ) : null}
      </div>

      <div className="badges-row">
        {source.verified_source ? (
          <span className="badge green">
            <CheckCircle2 size={12} />
            {t("verifiedBadge")}
          </span>
        ) : (
          <span className="badge amber">
            <FileWarning size={12} />
            {t("unverifiedBadge")}
          </span>
        )}

        {source.page != null ? (
          <span className="badge neutral">
            <BookOpen size={12} />
            {t("pageLabel")} {source.page}
          </span>
        ) : null}

        {source.section ? (
          <span className="badge neutral">
            {t("sectionLabel")}: <BdiText text={source.section} />
          </span>
        ) : null}

        {source.ocr_used ? (
          <span className="badge amber">
            <ScanText size={12} />
            {t("ocrBadge")}
          </span>
        ) : null}

        {typeof source.score === "number" ? (
          <span className="badge neutral">
            {t("scoreLabel")}: {Math.round(source.score * 100)}%
          </span>
        ) : null}
      </div>

      {source.excerpt ? (
        <div style={{ marginTop: "0.45rem" }}>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => setExpanded((prev) => !prev)}
          >
            {expanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
            <span>{expanded ? t("hideExcerpt") : t("showExcerpt")}</span>
          </button>
          {expanded ? (
            <div className="source-excerpt">
              <BdiText text={source.excerpt} />
            </div>
          ) : null}
        </div>
      ) : null}
    </article>
  );
}
