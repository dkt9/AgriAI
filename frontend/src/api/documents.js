import { apiRequest, uploadWithProgress } from "./client";

export function uploadDocument(formData, { onProgress, sync = false } = {}) {
  const path = sync ? "/api/documents?sync=true" : "/api/documents";
  return uploadWithProgress(path, formData, onProgress);
}

export function listDocuments(params = {}) {
  const search = new URLSearchParams();
  if (params.query) search.set("query", params.query);
  if (params.status) search.set("status", params.status);
  if (params.language) search.set("language", params.language);
  if (params.crop) search.set("crop", params.crop);
  if (params.topic) search.set("topic", params.topic);
  if (params.verifiedOnly) search.set("verified_only", "true");
  const qs = search.toString();
  return apiRequest(qs ? `/api/documents?${qs}` : "/api/documents");
}

export function getDocument(documentId) {
  return apiRequest(`/api/documents/${encodeURIComponent(documentId)}`);
}

export function getDocumentChunks(documentId) {
  return apiRequest(`/api/documents/${encodeURIComponent(documentId)}/chunks`);
}

export function reindexDocument(documentId, { sync = false } = {}) {
  const path = sync
    ? `/api/documents/${encodeURIComponent(documentId)}/reindex?sync=true`
    : `/api/documents/${encodeURIComponent(documentId)}/reindex`;
  return apiRequest(path, { method: "POST" });
}

export function deleteDocument(documentId) {
  return apiRequest(`/api/documents/${encodeURIComponent(documentId)}`, {
    method: "DELETE",
  });
}

export function parseDocumentPreview(file) {
  const formData = new FormData();
  formData.append("file", file);
  return apiRequest("/documents/parse", {
    method: "POST",
    body: formData,
  });
}

export function searchKnowledgeBase(payload) {
  return apiRequest("/api/search", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
