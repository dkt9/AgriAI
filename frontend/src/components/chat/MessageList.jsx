import { useEffect, useRef } from "react";
import { Sprout } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { STARTER_PROMPTS } from "../../utils/i18n";
import { SkeletonList } from "../common/Skeleton";
import { MessageBubble } from "./MessageBubble";

export function MessageList({
  messages,
  loadingMessages,
  pendingAnswer,
  onSelectPrompt,
  onClarifyClick,
}) {
  const { language, t } = useApp();
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, pendingAnswer]);

  if (loadingMessages) {
    return (
      <div className="messages-scroll">
        <SkeletonList rows={3} height="86px" />
      </div>
    );
  }

  if (messages.length === 0) {
    const prompts = STARTER_PROMPTS[language] || STARTER_PROMPTS.en;
    return (
      <div className="messages-scroll">
        <div className="empty-chat">
          <div
            className="brand-mark"
            style={{ width: "50px", height: "50px", margin: "0 auto 0.85rem" }}
            aria-hidden="true"
          >
            <Sprout size={26} />
          </div>
          <h1>{t("welcomeTitle")}</h1>
          <p>{t("welcomeSubtitle")}</p>
          <div style={{ fontSize: "0.84rem", fontWeight: 700, color: "var(--text-secondary)" }}>
            {t("suggestedQuestions")}
          </div>
          <div className="prompt-chips">
            {prompts.map((prompt) => (
              <button
                key={prompt}
                type="button"
                className="prompt-chip"
                onClick={() => onSelectPrompt(prompt)}
              >
                {prompt}
              </button>
            ))}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="messages-scroll">
      {messages.map((msg) => (
        <MessageBubble
          key={msg.id}
          message={msg}
          onClarifyClick={onClarifyClick}
        />
      ))}

      {pendingAnswer ? (
        <div className="message-card assistant" role="status" aria-live="polite">
          <div className="message-header">
            <strong>{t("assistant")}</strong>
            <span>{t("sending")}</span>
          </div>
          <SkeletonList rows={2} height="18px" />
        </div>
      ) : null}
      <div ref={bottomRef} />
    </div>
  );
}
