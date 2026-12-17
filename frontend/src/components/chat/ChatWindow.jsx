import { useState } from "react";
import { AlertCircle, Filter, RotateCcw, ShieldCheck } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { CATEGORY_LABELS } from "../../utils/i18n";
import { ChatInput } from "./ChatInput";
import { MessageList } from "./MessageList";

export function ChatWindow({
  messages,
  loadingMessages,
  pendingAnswer,
  question,
  onQuestionChange,
  onSend,
  errorState,
  onRetry,
  filters,
  onFiltersChange,
}) {
  const [showFilters, setShowFilters] = useState(false);
  const { language, metadataConfig, t } = useApp();

  const categories = metadataConfig.data?.categories || Object.keys(CATEGORY_LABELS);

  return (
    <section className="panel chat-window" aria-label={t("navChat")}>
      <div className="grounding-banner">
        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <ShieldCheck size={17} style={{ flexShrink: 0 }} />
          <span>{t("groundingBanner")}</span>
        </div>
        <button
          type="button"
          className="btn btn-sm"
          onClick={() => setShowFilters((prev) => !prev)}
          aria-expanded={showFilters}
        >
          <Filter size={14} />
          <span>{t("filtersToggle")}</span>
        </button>
      </div>

      {showFilters ? (
        <div className="filters-bar">
          <input
            type="text"
            className="input"
            placeholder={t("filterCropPlaceholder")}
            value={filters.crop}
            onChange={(e) => onFiltersChange({ ...filters, crop: e.target.value })}
          />
          <select
            className="select"
            aria-label={t("filterTopic")}
            value={filters.topic}
            onChange={(e) => onFiltersChange({ ...filters, topic: e.target.value })}
          >
            <option value="">{t("filterAllTopics")}</option>
            {categories.map((cat) => (
              <option key={cat} value={cat}>
                {CATEGORY_LABELS[cat]?.[language] || cat}
              </option>
            ))}
          </select>
          <select
            className="select"
            aria-label={t("filterLanguage")}
            value={filters.sourceLanguage}
            onChange={(e) => onFiltersChange({ ...filters, sourceLanguage: e.target.value })}
          >
            <option value="">{t("filterAllLanguages")}</option>
            <option value="ar">العربية (ar)</option>
            <option value="en">English (en)</option>
          </select>
          <label style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem", fontSize: "0.86rem" }}>
            <input
              type="checkbox"
              checked={filters.verifiedOnly}
              onChange={(e) => onFiltersChange({ ...filters, verifiedOnly: e.target.checked })}
            />
            <span>{t("filterVerifiedOnly")}</span>
          </label>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() =>
              onFiltersChange({ crop: "", topic: "", sourceLanguage: "", verifiedOnly: false })
            }
          >
            {t("clearFilters")}
          </button>
        </div>
      ) : null}

      <MessageList
        messages={messages}
        loadingMessages={loadingMessages}
        pendingAnswer={pendingAnswer}
        onSelectPrompt={(prompt) => onSend(prompt)}
        onClarifyClick={(clarifyText) =>
          onQuestionChange((prev) => (prev ? `${prev}\n${clarifyText}: ` : `${clarifyText}: `))
        }
      />

      {errorState ? (
        <div className="alert-box danger" style={{ margin: "0 1rem 0.65rem" }} role="alert">
          <AlertCircle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
          <div style={{ flex: 1 }}>{errorState.message}</div>
          {errorState.retryQuestion ? (
            <button type="button" className="btn btn-sm" onClick={onRetry}>
              <RotateCcw size={14} />
              <span>{t("retry")}</span>
            </button>
          ) : null}
        </div>
      ) : null}

      <ChatInput
        value={question}
        onChange={onQuestionChange}
        onSubmit={() => onSend(question)}
        disabled={pendingAnswer}
      />
    </section>
  );
}
