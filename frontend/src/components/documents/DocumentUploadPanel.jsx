import { useRef, useState } from "react";
import { AlertCircle, CheckCircle2, Eye, UploadCloud } from "lucide-react";
import { parseDocumentPreview, uploadDocument } from "../../api/documents";
import { useApp } from "../../context/AppContext";
import { BdiText } from "../common/BdiText";

const INITIAL_META = {
  title: "",
  publisher: "",
  publication_date: "",
  source_url: "",
  source_type: "extension_guide",
  language: "unknown",
  crops: "",
  topics: "",
  geographic_scope: "",
  verified_source: false,
};

export function DocumentUploadPanel({ onUploaded }) {
  const { language, metadataConfig, t } = useApp();
  const fileInputRef = useRef(null);
  const [file, setFile] = useState(null);
  const [meta, setMeta] = useState(INITIAL_META);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [statusMsg, setStatusMsg] = useState(null);
  const [errorMsg, setErrorMsg] = useState(null);
  const [previewData, setPreviewData] = useState(null);
  const [previewBusy, setPreviewBusy] = useState(false);

  const extensions = metadataConfig.data?.supported_extensions || [".pdf", ".docx", ".txt", ".md"];
  const maxSizeMb = metadataConfig.data?.max_upload_size_mb || 100;
  const maxBytes = maxSizeMb * 1024 * 1024;
  const sourceTypes = metadataConfig.data?.source_types || [
    { value: "extension_guide", label_en: "Extension Guide", label_ar: "دليل إرشادي" },
    { value: "research_publication", label_en: "Research Publication", label_ar: "بحث علمي" },
    { value: "user_upload_unverified", label_en: "User Upload (Unverified)", label_ar: "ملف مرفوع" },
  ];

  const validateClientFileSize = (candidate) => {
    if (candidate && candidate.size > maxBytes) {
      setErrorMsg(t("fileTooLargeError").replace("{max}", String(maxSizeMb)));
      return false;
    }
    return true;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!file || uploading) return;
    if (!validateClientFileSize(file)) return;

    setUploading(true);
    setProgress(0);
    setErrorMsg(null);
    setStatusMsg(null);

    try {
      const formData = new FormData();
      formData.append("file", file);
      if (meta.title.trim()) formData.append("title", meta.title.trim());
      if (meta.publisher.trim()) formData.append("publisher", meta.publisher.trim());
      if (meta.publication_date.trim()) formData.append("publication_date", meta.publication_date.trim());
      if (meta.source_url.trim()) formData.append("source_url", meta.source_url.trim());
      formData.append("source_type", meta.source_type);
      formData.append("language", meta.language);
      if (meta.crops.trim()) formData.append("crops", meta.crops.trim());
      if (meta.topics.trim()) formData.append("topics", meta.topics.trim());
      if (meta.geographic_scope.trim()) formData.append("geographic_scope", meta.geographic_scope.trim());
      formData.append("verified_source", String(meta.verified_source));

      const res = await uploadDocument(formData, {
        onProgress: (pct) => setProgress(pct),
      });

      setStatusMsg(res.message);
      setFile(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
      setMeta(INITIAL_META);
      setPreviewData(null);
      if (typeof onUploaded === "function") {
        onUploaded(res.document);
      }
    } catch (err) {
      setErrorMsg(err.message || "Upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handlePreviewParse = async () => {
    if (!file || previewBusy) return;
    if (!validateClientFileSize(file)) return;
    setPreviewBusy(true);
    setErrorMsg(null);
    try {
      const res = await parseDocumentPreview(file);
      setPreviewData(res.document);
    } catch (err) {
      setErrorMsg(err.message || "Preview parse failed.");
    } finally {
      setPreviewBusy(false);
    }
  };

  return (
    <section className="panel card-section">
      <h2>{t("uploadTitle")}</h2>
      <p style={{ margin: "0 0 0.85rem", fontSize: "0.84rem", color: "var(--text-secondary)" }}>
        {t("uploadGuidance")}{" "}
        <bdi dir="ltr">
          <strong>{extensions.join(", ")}</strong>
        </bdi>{" "}
        · {t("maxSizeLabel")} <bdi dir="ltr">{maxSizeMb} MB</bdi>
      </p>

      <form onSubmit={handleSubmit} className="form-grid">
        <div className="form-field full">
          <label htmlFor="doc-file-input">{t("fileLabel")}</label>
          <input
            ref={fileInputRef}
            id="doc-file-input"
            type="file"
            className="input"
            accept={extensions.join(",")}
            onChange={(e) => {
              const selected = e.target.files?.[0] || null;
              setFile(selected);
              setPreviewData(null);
              setStatusMsg(null);
              setErrorMsg(null);
              if (selected) {
                validateClientFileSize(selected);
              }
            }}
          />
        </div>

        <div className="form-field">
          <label htmlFor="doc-title-input">{t("titleLabel")}</label>
          <input
            id="doc-title-input"
            type="text"
            className="input"
            value={meta.title}
            onChange={(e) => setMeta({ ...meta, title: e.target.value })}
          />
        </div>

        <div className="form-field">
          <label htmlFor="doc-publisher-input">{t("publisherLabel")}</label>
          <input
            id="doc-publisher-input"
            type="text"
            className="input"
            value={meta.publisher}
            onChange={(e) => setMeta({ ...meta, publisher: e.target.value })}
          />
        </div>

        <div className="form-field">
          <label htmlFor="doc-source-type">{t("sourceTypeLabel")}</label>
          <select
            id="doc-source-type"
            className="select"
            value={meta.source_type}
            onChange={(e) => setMeta({ ...meta, source_type: e.target.value })}
          >
            {sourceTypes.map((st) => (
              <option key={st.value} value={st.value}>
                {language === "ar" ? st.label_ar : st.label_en}
              </option>
            ))}
          </select>
        </div>

        <div className="form-field">
          <label htmlFor="doc-lang">{t("languageLabel")}</label>
          <select
            id="doc-lang"
            className="select"
            value={meta.language}
            onChange={(e) => setMeta({ ...meta, language: e.target.value })}
          >
            <option value="unknown">Auto-detect</option>
            <option value="ar">العربية (ar)</option>
            <option value="en">English (en)</option>
            <option value="mixed">Mixed (ar + en)</option>
          </select>
        </div>

        <div className="form-field">
          <label htmlFor="doc-crops">{t("cropsLabel")}</label>
          <input
            id="doc-crops"
            type="text"
            className="input"
            placeholder="tomato, wheat, coffee"
            value={meta.crops}
            onChange={(e) => setMeta({ ...meta, crops: e.target.value })}
          />
        </div>

        <div className="form-field">
          <label htmlFor="doc-topics">{t("topicsLabel")}</label>
          <input
            id="doc-topics"
            type="text"
            className="input"
            placeholder="irrigation, plant_diseases"
            value={meta.topics}
            onChange={(e) => setMeta({ ...meta, topics: e.target.value })}
          />
        </div>

        <div className="form-field">
          <label htmlFor="doc-pubdate">{t("pubDateLabel")}</label>
          <input
            id="doc-pubdate"
            type="text"
            className="input"
            placeholder="2024"
            value={meta.publication_date}
            onChange={(e) => setMeta({ ...meta, publication_date: e.target.value })}
          />
        </div>

        <div className="form-field">
          <label htmlFor="doc-geoscope">{t("geoScopeLabel")}</label>
          <input
            id="doc-geoscope"
            type="text"
            className="input"
            placeholder="Yemen Highlands"
            value={meta.geographic_scope}
            onChange={(e) => setMeta({ ...meta, geographic_scope: e.target.value })}
          />
        </div>

        <div className="form-field full">
          <label htmlFor="doc-url">{t("sourceUrlLabel")}</label>
          <input
            id="doc-url"
            type="url"
            className="input"
            placeholder="https://..."
            value={meta.source_url}
            onChange={(e) => setMeta({ ...meta, source_url: e.target.value })}
          />
        </div>

        <div className="form-field full">
          <label style={{ display: "inline-flex", alignItems: "center", gap: "0.45rem", cursor: "pointer" }}>
            <input
              type="checkbox"
              checked={meta.verified_source}
              onChange={(e) => setMeta({ ...meta, verified_source: e.target.checked })}
            />
            <span>{t("verifiedCheckbox")}</span>
          </label>
        </div>

        <div className="form-field full" style={{ flexDirection: "row", flexWrap: "wrap", gap: "0.55rem" }}>
          <button
            type="submit"
            className="btn btn-primary"
            disabled={!file || uploading}
          >
            <UploadCloud size={16} />
            <span>{uploading ? `${t("uploadingBtn")} ${progress}%` : t("uploadBtn")}</span>
          </button>

          <button
            type="button"
            className="btn"
            disabled={!file || uploading || previewBusy}
            onClick={handlePreviewParse}
          >
            <Eye size={16} />
            <span>{t("previewParseBtn")}</span>
          </button>
        </div>
      </form>

      {uploading ? (
        <div className="progress-track" role="progressbar" aria-valuenow={progress} aria-valuemin={0} aria-valuemax={100}>
          <div className="progress-fill" style={{ width: `${progress}%` }} />
        </div>
      ) : null}

      {statusMsg ? (
        <div className="alert-box info">
          <CheckCircle2 size={17} style={{ flexShrink: 0 }} />
          <span>{statusMsg}</span>
        </div>
      ) : null}

      {errorMsg ? (
        <div className="alert-box danger" role="alert">
          <AlertCircle size={17} style={{ flexShrink: 0 }} />
          <span>{errorMsg}</span>
        </div>
      ) : null}

      {previewData ? (
        <div style={{ marginTop: "0.85rem", padding: "0.75rem", background: "var(--bg-canvas)", borderRadius: "8px", border: "1px solid var(--border-subtle)" }}>
          <div style={{ fontWeight: 700, fontSize: "0.86rem", marginBottom: "0.35rem" }}>
            {t("previewParseTitle")} — <bdi dir="ltr">{previewData.extraction_method}</bdi> ({previewData.character_count} chars)
          </div>
          <pre style={{ margin: 0, maxHeight: "180px", overflowY: "auto", whiteSpace: "pre-wrap", fontSize: "0.8rem" }}>
            <BdiText text={previewData.text.slice(0, 1500)} />
          </pre>
        </div>
      ) : null}
    </section>
  );
}
