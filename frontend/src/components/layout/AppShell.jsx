import { Database, Globe, MessageSquareText, Settings, Sprout } from "lucide-react";
import { useApp } from "../../context/AppContext";

export function AppShell({ children }) {
  const { activeTab, setActiveTab, toggleLanguage, readiness, t } = useApp();

  const statusKey = readiness.loading
    ? "checking"
    : readiness.data?.status || "unhealthy";
  const statusLabel = readiness.loading
    ? t("statusChecking")
    : statusKey === "healthy"
    ? t("statusOnline")
    : statusKey === "degraded"
    ? t("statusDegraded")
    : t("statusUnhealthy");

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand-group">
          <div className="brand-mark" aria-hidden="true">
            <Sprout size={21} />
          </div>
          <div>
            <p className="brand-title">{t("brandName")}</p>
            <p className="brand-subtitle">{t("brandTagline")}</p>
          </div>
        </div>

        <nav className="nav-tabs" aria-label="Main navigation">
          <button
            type="button"
            className={`nav-tab ${activeTab === "chat" ? "active" : ""}`}
            onClick={() => setActiveTab("chat")}
          >
            <MessageSquareText size={16} />
            <span>{t("navChat")}</span>
          </button>
          <button
            type="button"
            className={`nav-tab ${activeTab === "documents" ? "active" : ""}`}
            onClick={() => setActiveTab("documents")}
          >
            <Database size={16} />
            <span>{t("navDocuments")}</span>
          </button>
          <button
            type="button"
            className={`nav-tab ${activeTab === "settings" ? "active" : ""}`}
            onClick={() => setActiveTab("settings")}
          >
            <Settings size={16} />
            <span>{t("navSettings")}</span>
          </button>
        </nav>

        <div className="topbar-actions">
          <button
            type="button"
            className="status-pill"
            onClick={() => setActiveTab("settings")}
            title={readiness.error || statusLabel}
          >
            <span className={`status-dot ${statusKey}`} aria-hidden="true" />
            <span>{statusLabel}</span>
          </button>

          <button type="button" className="btn btn-sm" onClick={toggleLanguage}>
            <Globe size={15} />
            <span>{t("switchLanguage")}</span>
          </button>
        </div>
      </header>

      <main className="main-content">{children}</main>
    </div>
  );
}
