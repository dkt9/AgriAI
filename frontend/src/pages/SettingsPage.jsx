import { RefreshCw } from "lucide-react";
import { SkeletonList } from "../components/common/Skeleton";
import { useApp } from "../context/AppContext";

function DependencyRow({ label, dep }) {
  const state = dep?.status || "unavailable";
  const badgeClass =
    state === "connected" || state === "ready"
      ? "green"
      : state === "fallback"
      ? "amber"
      : "red";

  return (
    <div
      style={{
        display: "flex",
        justifyContent: "space-between",
        alignItems: "center",
        gap: "0.75rem",
        padding: "0.6rem 0",
        borderBottom: "1px solid var(--border-subtle)",
      }}
    >
      <div>
        <div style={{ fontWeight: 600 }}>{label}</div>
        {dep?.detail ? (
          <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
            <bdi dir="ltr">{dep.detail}</bdi>
          </div>
        ) : null}
      </div>
      <span className={`badge ${badgeClass}`}>{state}</span>
    </div>
  );
}

export function SettingsPage() {
  const {
    language,
    setLanguage,
    readiness,
    refreshSystemStatus,
    metadataConfig,
    refreshMetadata,
    t,
  } = useApp();

  return (
    <div>
      <header className="page-header">
        <h1>{t("settingsTitle")}</h1>
        <p>{t("settingsSubtitle")}</p>
      </header>

      <div className="grid-two">
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          <section className="panel card-section">
            <h2>{t("langSettingTitle")}</h2>
            <p style={{ margin: "0 0 0.85rem", fontSize: "0.88rem", color: "var(--text-secondary)" }}>
              {t("langSettingDesc")}
            </p>
            <div style={{ display: "flex", gap: "0.6rem" }}>
              <button
                type="button"
                className={`btn ${language === "en" ? "btn-primary" : ""}`}
                onClick={() => setLanguage("en")}
              >
                English (LTR)
              </button>
              <button
                type="button"
                className={`btn ${language === "ar" ? "btn-primary" : ""}`}
                onClick={() => setLanguage("ar")}
              >
                العربية (RTL)
              </button>
            </div>
          </section>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          <section className="panel card-section">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.5rem" }}>
              <h2 style={{ margin: 0 }}>{t("readinessTitle")}</h2>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => {
                  refreshSystemStatus();
                  refreshMetadata();
                }}
              >
                <RefreshCw size={14} />
                <span>{t("refreshStatus")}</span>
              </button>
            </div>

            {readiness.loading ? (
              <SkeletonList rows={4} height="42px" />
            ) : readiness.data ? (
              <div>
                <DependencyRow label={t("depPostgres")} dep={readiness.data.postgresql} />
                <DependencyRow label={t("depQdrant")} dep={readiness.data.qdrant} />
                <DependencyRow label={t("depEmbeddings")} dep={readiness.data.embeddings} />
                <DependencyRow label={t("depLlm")} dep={readiness.data.llm} />
              </div>
            ) : (
              <div className="alert-box danger">
                {readiness.error || "Backend unavailable"} — Ensure FastAPI is running on port 8000 (e.g.{" "}
                <bdi dir="ltr">backend/.venv/bin/uvicorn app.main:app --port 8000</bdi>).
              </div>
            )}
          </section>

          <section className="panel card-section">
            <h2>{t("activeConfigTitle")}</h2>
            {metadataConfig.loading ? (
              <SkeletonList rows={3} height="28px" />
            ) : metadataConfig.data ? (
              <div style={{ fontSize: "0.88rem", display: "grid", gap: "0.4rem" }}>
                <div>
                  <strong>Embedding:</strong>{" "}
                  <bdi dir="ltr">
                    {metadataConfig.data.embedding_provider} / {metadataConfig.data.embedding_model}
                  </bdi>
                </div>
                <div>
                  <strong>Reranker:</strong>{" "}
                  <bdi dir="ltr">{metadataConfig.data.reranker_provider}</bdi>
                </div>
                <div>
                  <strong>LLM:</strong>{" "}
                  <bdi dir="ltr">
                    {metadataConfig.data.llm_provider}
                    {metadataConfig.data.llm_model ? ` / ${metadataConfig.data.llm_model}` : ""}
                  </bdi>
                </div>
                <div>
                  <strong>Admin Guard:</strong>{" "}
                  {metadataConfig.data.admin_auth_required ? "Enabled" : "Open (local dev)"}
                </div>
              </div>
            ) : (
              <div className="alert-box danger">{metadataConfig.error}</div>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
