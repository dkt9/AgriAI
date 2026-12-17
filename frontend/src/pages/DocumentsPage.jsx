import { useCallback, useEffect, useState } from "react";
import {
  deleteDocument,
  getDocumentChunks,
  listDocuments,
  reindexDocument,
} from "../api/documents";
import { ConfirmModal } from "../components/common/ConfirmModal";
import { ChunkViewerModal } from "../components/documents/ChunkViewerModal";
import { DocumentTable } from "../components/documents/DocumentTable";
import { DocumentUploadPanel } from "../components/documents/DocumentUploadPanel";
import { RetrievalInspector } from "../components/documents/RetrievalInspector";
import { useApp } from "../context/AppContext";

export function DocumentsPage() {
  const { t } = useApp();
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState(null);
  const [busyDocId, setBusyDocId] = useState(null);

  const [filters, setFilters] = useState({
    query: "",
    status: "",
    language: "",
    verifiedOnly: false,
  });

  const [chunkModal, setChunkModal] = useState({
    open: false,
    document: null,
    chunks: [],
    loading: false,
    error: null,
  });

  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadDocuments = useCallback(async ({ silent = false } = {}) => {
    if (!silent) setLoading(true);
    try {
      const data = await listDocuments(filters);
      setDocuments(data.items || []);
      setErrorMsg(null);
    } catch (err) {
      setErrorMsg(err.message || "Failed to load documents.");
    } finally {
      if (!silent) setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  // Poll non-blockingly while any document is actively uploading/processing
  useEffect(() => {
    const hasPending = documents.some(
      (doc) => doc.status === "uploaded" || doc.status === "processing"
    );
    if (!hasPending) return undefined;

    const timer = setInterval(() => {
      loadDocuments({ silent: true });
    }, 2000);
    return () => clearInterval(timer);
  }, [documents, loadDocuments]);

  const handleViewChunks = async (doc) => {
    setChunkModal({
      open: true,
      document: doc,
      chunks: [],
      loading: true,
      error: null,
    });
    try {
      const data = await getDocumentChunks(doc.id);
      setChunkModal((prev) => ({
        ...prev,
        chunks: data.items || [],
        loading: false,
      }));
    } catch (err) {
      setChunkModal((prev) => ({
        ...prev,
        loading: false,
        error: err.message,
      }));
    }
  };

  const handleReindex = async (docId) => {
    setBusyDocId(docId);
    setErrorMsg(null);
    try {
      await reindexDocument(docId);
      await loadDocuments({ silent: true });
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setBusyDocId(null);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget || deleting) return;
    setDeleting(true);
    setErrorMsg(null);
    try {
      await deleteDocument(deleteTarget.id);
      setDocuments((prev) => prev.filter((d) => d.id !== deleteTarget.id));
      setDeleteTarget(null);
    } catch (err) {
      setErrorMsg(err.message);
      setDeleteTarget(null);
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div>
      <header className="page-header">
        <h1>{t("kbTitle")}</h1>
        <p>{t("kbSubtitle")}</p>
      </header>

      {errorMsg ? (
        <div className="alert-box danger" style={{ marginBottom: "1rem" }} role="alert">
          {errorMsg}
        </div>
      ) : null}

      <div className="grid-two">
        <DocumentUploadPanel onUploaded={() => loadDocuments({ silent: true })} />

        <div>
          <DocumentTable
            documents={documents}
            loading={loading}
            filters={filters}
            onFiltersChange={setFilters}
            onViewChunks={handleViewChunks}
            onReindex={handleReindex}
            onRequestDelete={setDeleteTarget}
            busyDocId={busyDocId}
          />
          <RetrievalInspector />
        </div>
      </div>

      <ChunkViewerModal
        open={chunkModal.open}
        document={chunkModal.document}
        chunks={chunkModal.chunks}
        loading={chunkModal.loading}
        error={chunkModal.error}
        onClose={() => setChunkModal((prev) => ({ ...prev, open: false }))}
      />

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title={t("deleteDocTitle")}
        message={t("deleteDocBody")}
        confirmLabel={t("confirmDelete")}
        cancelLabel={t("cancel")}
        onConfirm={handleConfirmDelete}
        onCancel={() => setDeleteTarget(null)}
        busy={deleting}
      />
    </div>
  );
}
