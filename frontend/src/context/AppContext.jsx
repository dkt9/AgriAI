import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { fetchMetadataConfig, fetchReadiness } from "../api/health";
import { TRANSLATIONS } from "../utils/i18n";

const LANG_STORAGE_KEY = "agriai_ui_language";

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const [language, setLanguageState] = useState(() => {
    try {
      const saved = localStorage.getItem(LANG_STORAGE_KEY);
      return saved === "ar" ? "ar" : "en";
    } catch {
      return "en";
    }
  });

  const [activeTab, setActiveTab] = useState("chat");
  const [readiness, setReadiness] = useState({
    loading: true,
    data: null,
    error: null,
  });
  const [metadataConfig, setMetadataConfig] = useState({
    loading: true,
    data: null,
    error: null,
  });

  const dir = language === "ar" ? "rtl" : "ltr";

  useEffect(() => {
    document.documentElement.lang = language;
    document.documentElement.dir = dir;
    try {
      localStorage.setItem(LANG_STORAGE_KEY, language);
    } catch {
      // Ignore storage error
    }
  }, [language, dir]);

  const setLanguage = useCallback((nextLang) => {
    setLanguageState(nextLang === "ar" ? "ar" : "en");
  }, []);

  const toggleLanguage = useCallback(() => {
    setLanguageState((prev) => (prev === "ar" ? "en" : "ar"));
  }, []);

  const refreshSystemStatus = useCallback(async () => {
    setReadiness((prev) => ({ ...prev, loading: true, error: null }));
    try {
      const data = await fetchReadiness();
      setReadiness({ loading: false, data, error: null });
    } catch (err) {
      setReadiness({
        loading: false,
        data: err?.detail?.status ? err.detail : null,
        error: err.message || "Unavailable",
      });
    }
  }, []);

  const refreshMetadata = useCallback(async () => {
    setMetadataConfig((prev) => ({ ...prev, loading: true, error: null }));
    try {
      const data = await fetchMetadataConfig();
      setMetadataConfig({ loading: false, data, error: null });
    } catch (err) {
      setMetadataConfig({ loading: false, data: null, error: err.message });
    }
  }, []);

  useEffect(() => {
    refreshSystemStatus();
    refreshMetadata();
  }, [refreshSystemStatus, refreshMetadata]);

  // Auto-recheck if backend was still starting up when UI loaded
  useEffect(() => {
    if (!readiness.loading && !readiness.data) {
      const timer = setInterval(() => {
        refreshSystemStatus();
        refreshMetadata();
      }, 8000);
      return () => clearInterval(timer);
    }
    return undefined;
  }, [readiness.loading, readiness.data, refreshSystemStatus, refreshMetadata]);

  const t = useCallback(
    (key) => TRANSLATIONS[language]?.[key] ?? TRANSLATIONS.en[key] ?? key,
    [language]
  );

  return (
    <AppContext.Provider
      value={{
        language,
        dir,
        setLanguage,
        toggleLanguage,
        activeTab,
        setActiveTab,
        readiness,
        refreshSystemStatus,
        metadataConfig,
        refreshMetadata,
        t,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) {
    throw new Error("useApp must be used inside AppProvider");
  }
  return ctx;
}
