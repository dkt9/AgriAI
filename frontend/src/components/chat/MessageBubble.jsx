import { useState } from "react";
import { AlertTriangle, HelpCircle, ShieldAlert, ThumbsDown, ThumbsUp } from "lucide-react";
import { submitFeedback } from "../../api/chat";
import { useApp } from "../../context/AppContext";
import { formatDate } from "../../utils/formatters";
import { BdiText } from "../common/BdiText";
import { SourceCard } from "./SourceCard";

function cleanInlineMarkdown(text) {
  return (text || "")
    .replace(/\*\*/g, "")
    .replace(/(^|\s)\*([^*\n]+)\*/g, "$1$2")
    .trim();
}

function FormattedAnswer({ text }) {
  const lines = (text || "").split("\n");
  const blocks = [];
  let listItems = [];

  const flushList = (keyPrefix) => {
    if (listItems.length > 0) {
      blocks.push(
        <ul key={`${keyPrefix}-ul`} className="message-list">
          {listItems.map((item, idx) => (
            <li key={idx}>
              <BdiText text={item} />
            </li>
          ))}
        </ul>
      );
      listItems = [];
    }
  };

  lines.forEach((rawLine, idx) => {
    const line = rawLine.trim();
    if (!line) {
      flushList(idx);
      return;
    }
    if (line.startsWith("### ") || line.startsWith("#### ")) {
      flushList(idx);
      blocks.push(
        <h3 key={`h-${idx}`} className="message-heading">
          <BdiText text={cleanInlineMarkdown(line.replace(/^#{3,4}\s+/, ""))} />
        </h3>
      );
      return;
    }
    if (line.startsWith("- ") || line.startsWith("* ")) {
      listItems.push(cleanInlineMarkdown(line.slice(2)));
      return;
    }
    flushList(idx);
    blocks.push(
      <p key={`p-${idx}`} className="message-paragraph">
        <BdiText text={cleanInlineMarkdown(line)} />
      </p>
    );
  });

  flushList("end");
  return <div className="message-body">{blocks}</div>;
}

export function MessageBubble({ message, onClarifyClick }) {
  const { language, t } = useApp();
  const [feedbackState, setFeedbackState] = useState({
    helpful: null,
    comment: "",
    showComment: false,
    saved: false,
    submitting: false,
    error: null,
  });

  const isUser = message.role === "user";
  const validSources = (message.sources || []).filter(
    (src) => src && src.document_id && src.chunk_id
  );
  const safetyNotice =
    message.safety_notice || message.retrieval_diagnostics?.safety_notice || null;

  const handleVote = async (helpful) => {
    if (!message.id || message.isOptimistic) return;
    setFeedbackState((prev) => ({ ...prev, submitting: true, error: null }));
    try {
      await submitFeedback({
        message_id: message.id,
        helpful,
        comment: feedbackState.comment || null,
      });
      setFeedbackState((prev) => ({
        ...prev,
        helpful,
        showComment: !helpful,
        saved: true,
        submitting: false,
      }));
    } catch (err) {
      setFeedbackState((prev) => ({
        ...prev,
        submitting: false,
        error: err.message,
      }));
    }
  };

  const handleSaveComment = async (e) => {
    e.preventDefault();
    if (feedbackState.helpful === null || !message.id) return;
    await handleVote(feedbackState.helpful);
    setFeedbackState((prev) => ({ ...prev, showComment: false }));
  };

  return (
    <div className={`message-card ${isUser ? "user" : "assistant"}`}>
      <div className="message-header">
        <strong>{isUser ? t("you") : t("assistant")}</strong>
        <div style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
          {!isUser && message.generation_mode && !message.insufficient_evidence ? (
            <span className="badge neutral">
              {message.generation_mode === "extractive"
                ? t("modeExtractive")
                : t("modeGenerated")}
            </span>
          ) : null}
          {message.created_at ? <span>{formatDate(message.created_at, language)}</span> : null}
        </div>
      </div>

      {isUser ? (
        <div className="message-body">
          <BdiText text={message.content} />
        </div>
      ) : (
        <>
          {message.insufficient_evidence ? (
            <div className="alert-box warning" style={{ marginTop: 0, marginBottom: "0.65rem" }}>
              <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
              <strong>{t("insufficientTitle")}</strong>
            </div>
          ) : null}

          <FormattedAnswer text={message.content} />

          {message.clarifying_questions?.length > 0 ? (
            <div className="clarifying-box">
              <div style={{ display: "flex", alignItems: "center", gap: "0.4rem", fontWeight: 700 }}>
                <HelpCircle size={15} />
                <span>{t("clarifyingHeading")}</span>
              </div>
              <ul>
                {message.clarifying_questions.map((q, idx) => (
                  <li key={idx}>
                    {onClarifyClick ? (
                      <button
                        type="button"
                        onClick={() => onClarifyClick(q)}
                        style={{
                          border: "none",
                          background: "transparent",
                          padding: 0,
                          textAlign: "start",
                          cursor: "pointer",
                          textDecoration: "underline",
                          textDecorationStyle: "dotted",
                        }}
                      >
                        {q}
                      </button>
                    ) : (
                      q
                    )}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          {safetyNotice ? (
            <div className="alert-box info">
              <ShieldAlert size={17} style={{ flexShrink: 0, marginTop: "2px" }} />
              <span>{safetyNotice}</span>
            </div>
          ) : null}

          {validSources.length > 0 ? (
            <section className="sources-section" aria-label={t("sourcesHeading")}>
              <h4 className="sources-title">
                {t("sourcesHeading")} ({validSources.length})
              </h4>
              <div className="sources-grid">
                {validSources.map((src) => (
                  <SourceCard key={`${src.chunk_id}-${src.citation_id || ""}`} source={src} />
                ))}
              </div>
            </section>
          ) : null}

          {!message.isOptimistic && message.id ? (
            <div className="feedback-row">
              <button
                type="button"
                className={`btn btn-sm ${feedbackState.helpful === true ? "btn-primary" : ""}`}
                disabled={feedbackState.submitting}
                onClick={() => handleVote(true)}
              >
                <ThumbsUp size={14} />
                <span>{t("helpfulYes")}</span>
              </button>
              <button
                type="button"
                className={`btn btn-sm ${feedbackState.helpful === false ? "btn-danger" : ""}`}
                disabled={feedbackState.submitting}
                onClick={() => handleVote(false)}
              >
                <ThumbsDown size={14} />
                <span>{t("helpfulNo")}</span>
              </button>
              {feedbackState.saved ? (
                <span style={{ fontSize: "0.8rem", color: "var(--brand-primary)", fontWeight: 600 }}>
                  {t("feedbackThanks")}
                </span>
              ) : null}
              {feedbackState.error ? (
                <span style={{ fontSize: "0.8rem", color: "var(--accent-danger)" }}>
                  {feedbackState.error}
                </span>
              ) : null}

              {feedbackState.showComment ? (
                <form
                  onSubmit={handleSaveComment}
                  style={{ display: "flex", gap: "0.4rem", width: "100%", marginTop: "0.35rem" }}
                >
                  <input
                    type="text"
                    className="input"
                    style={{ flex: 1 }}
                    placeholder={t("feedbackPlaceholder")}
                    value={feedbackState.comment}
                    onChange={(e) =>
                      setFeedbackState((prev) => ({ ...prev, comment: e.target.value }))
                    }
                  />
                  <button type="submit" className="btn btn-sm btn-primary" disabled={feedbackState.submitting}>
                    {t("submitFeedback")}
                  </button>
                </form>
              ) : null}
            </div>
          ) : null}
        </>
      )}
    </div>
  );
}
