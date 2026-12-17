import { Plus, Trash2 } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { formatDate } from "../../utils/formatters";
import { SkeletonList } from "../common/Skeleton";

export function ConversationSidebar({
  conversations,
  loading,
  activeId,
  onSelect,
  onNewChat,
  onRequestDelete,
}) {
  const { language, t } = useApp();

  return (
    <aside className="panel sidebar-panel" aria-label={t("conversationsTitle")}>
      <div className="sidebar-header">
        <h2>{t("conversationsTitle")}</h2>
        <button type="button" className="btn btn-primary btn-sm" onClick={onNewChat}>
          <Plus size={15} />
          <span>{t("newChat")}</span>
        </button>
      </div>

      {loading ? (
        <SkeletonList rows={5} height="48px" />
      ) : conversations.length === 0 ? (
        <p style={{ color: "var(--text-muted)", fontSize: "0.86rem", margin: "0.5rem 0" }}>
          {t("noConversations")}
        </p>
      ) : (
        <div className="conversation-list">
          {conversations.map((conv) => (
            <div
              key={conv.id}
              className={`conversation-item ${activeId === conv.id ? "active" : ""}`}
            >
              <button
                type="button"
                className="conversation-item-btn"
                onClick={() => onSelect(conv.id)}
              >
                <span className="conversation-title">{conv.title}</span>
                <span className="conversation-meta">
                  {conv.message_count} · {formatDate(conv.updated_at, language)}
                </span>
              </button>
              <button
                type="button"
                className="btn btn-sm"
                aria-label={`${t("confirmDelete")} ${conv.title}`}
                onClick={() => onRequestDelete(conv)}
                style={{ padding: "0.25rem 0.4rem" }}
              >
                <Trash2 size={14} />
              </button>
            </div>
          ))}
        </div>
      )}
    </aside>
  );
}
