import { Send } from "lucide-react";
import { useApp } from "../../context/AppContext";

export function ChatInput({ value, onChange, onSubmit, disabled }) {
  const { t } = useApp();

  const handleKeyDown = (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent?.isComposing) {
      event.preventDefault();
      if (!disabled && value.trim()) {
        onSubmit();
      }
    }
  };

  return (
    <div className="chat-composer">
      <form
        className="composer-form"
        onSubmit={(e) => {
          e.preventDefault();
          if (!disabled && value.trim()) {
            onSubmit();
          }
        }}
      >
        <label htmlFor="agriai-question-input" className="mobile-only" style={{ position: "absolute", left: "-9999px" }}>
          {t("inputPlaceholder")}
        </label>
        <textarea
          id="agriai-question-input"
          className="composer-textarea"
          rows={2}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={t("inputPlaceholder")}
          disabled={disabled}
        />
        <button
          type="submit"
          className="btn btn-primary"
          disabled={disabled || !value.trim()}
          style={{ minHeight: "48px" }}
        >
          <Send size={16} />
          <span>{disabled ? t("sending") : t("send")}</span>
        </button>
      </form>
    </div>
  );
}
