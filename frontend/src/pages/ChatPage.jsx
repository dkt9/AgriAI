import { useCallback, useEffect, useState } from "react";
import {
  deleteConversation,
  getConversation,
  listConversations,
  sendChatQuestion,
} from "../api/chat";
import { ChatWindow } from "../components/chat/ChatWindow";
import { ConversationSidebar } from "../components/chat/ConversationSidebar";
import { ConfirmModal } from "../components/common/ConfirmModal";
import { useApp } from "../context/AppContext";

export function ChatPage() {
  const { language, t } = useApp();
  const [conversations, setConversations] = useState([]);
  const [loadingConversations, setLoadingConversations] = useState(true);
  const [activeConversationId, setActiveConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [loadingMessages, setLoadingMessages] = useState(false);

  const [question, setQuestion] = useState("");
  const [pendingAnswer, setPendingAnswer] = useState(false);
  const [errorState, setErrorState] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const [filters, setFilters] = useState({
    crop: "",
    topic: "",
    sourceLanguage: "",
    verifiedOnly: false,
  });

  const loadConversations = useCallback(async () => {
    setLoadingConversations(true);
    try {
      const data = await listConversations();
      setConversations(data.items || []);
    } catch {
      // Keep sidebar non-blocking even if history fetch fails
    } finally {
      setLoadingConversations(false);
    }
  }, []);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  const handleSelectConversation = async (conversationId) => {
    setActiveConversationId(conversationId);
    setErrorState(null);
    setLoadingMessages(true);
    try {
      const detail = await getConversation(conversationId);
      setMessages(detail.messages || []);
    } catch (err) {
      setErrorState({ message: err.message });
    } finally {
      setLoadingMessages(false);
    }
  };

  const handleNewChat = () => {
    setActiveConversationId(null);
    setMessages([]);
    setErrorState(null);
  };

  const buildPayloadFilters = () => {
    const crops = filters.crop
      .split(",")
      .map((s) => s.trim().toLowerCase())
      .filter(Boolean);
    const hasFilters =
      crops.length > 0 ||
      filters.topic ||
      filters.sourceLanguage ||
      filters.verifiedOnly;

    if (!hasFilters) return null;
    return {
      crop: crops,
      topic: filters.topic ? [filters.topic] : [],
      language: filters.sourceLanguage || null,
      verified_only: Boolean(filters.verifiedOnly),
    };
  };

  const handleSend = async (rawText) => {
    const trimmed = (rawText || "").trim();
    if (!trimmed || pendingAnswer) return;

    const optimisticId = `temp-user-${Date.now()}`;
    const optimisticMsg = {
      id: optimisticId,
      role: "user",
      content: trimmed,
      created_at: new Date().toISOString(),
      isOptimistic: true,
    };

    setMessages((prev) => [...prev, optimisticMsg]);
    setQuestion("");
    setErrorState(null);
    setPendingAnswer(true);

    try {
      const response = await sendChatQuestion({
        question: trimmed,
        conversation_id: activeConversationId,
        language: "auto",
        filters: buildPayloadFilters(),
      });

      setActiveConversationId(response.conversation_id);
      const assistantMsg = {
        id: response.message_id,
        conversation_id: response.conversation_id,
        role: "assistant",
        content: response.answer,
        insufficient_evidence: response.insufficient_evidence,
        generation_mode: response.generation_mode,
        sources: response.sources || [],
        clarifying_questions: response.clarifying_questions || [],
        safety_notice: response.safety_notice || null,
        retrieval_diagnostics: response.retrieval_diagnostics || null,
        created_at: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, assistantMsg]);
      loadConversations();
    } catch (err) {
      // Preserve user question on failure and remove unconfirmed optimistic item
      setMessages((prev) => prev.filter((m) => m.id !== optimisticId));
      setQuestion(trimmed);
      setErrorState({
        message: err.message || "Unable to complete request.",
        retryQuestion: trimmed,
      });
    } finally {
      setPendingAnswer(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget || deleting) return;
    setDeleting(true);
    try {
      await deleteConversation(deleteTarget.id);
      setConversations((prev) => prev.filter((c) => c.id !== deleteTarget.id));
      if (activeConversationId === deleteTarget.id) {
        handleNewChat();
      }
      setDeleteTarget(null);
    } catch (err) {
      setErrorState({ message: err.message });
      setDeleteTarget(null);
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="chat-layout">
      <ConversationSidebar
        conversations={conversations}
        loading={loadingConversations}
        activeId={activeConversationId}
        onSelect={handleSelectConversation}
        onNewChat={handleNewChat}
        onRequestDelete={setDeleteTarget}
      />

      <ChatWindow
        messages={messages}
        loadingMessages={loadingMessages}
        pendingAnswer={pendingAnswer}
        question={question}
        onQuestionChange={setQuestion}
        onSend={handleSend}
        errorState={errorState}
        onRetry={() => errorState?.retryQuestion && handleSend(errorState.retryQuestion)}
        filters={filters}
        onFiltersChange={setFilters}
      />

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title={t("deleteConversationTitle")}
        message={t("deleteConversationBody")}
        confirmLabel={t("confirmDelete")}
        cancelLabel={t("cancel")}
        onConfirm={handleConfirmDelete}
        onCancel={() => setDeleteTarget(null)}
        busy={deleting}
      />
    </div>
  );
}
