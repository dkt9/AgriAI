import { apiRequest } from "./client";

export function sendChatQuestion(payload) {
  return apiRequest("/api/chat", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listConversations() {
  return apiRequest("/api/conversations");
}

export function getConversation(conversationId) {
  return apiRequest(`/api/conversations/${encodeURIComponent(conversationId)}`);
}

export function deleteConversation(conversationId) {
  return apiRequest(`/api/conversations/${encodeURIComponent(conversationId)}`, {
    method: "DELETE",
  });
}

export function submitFeedback(payload) {
  return apiRequest("/api/feedback", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
