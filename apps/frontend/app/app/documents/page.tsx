"use client";

import { ChangeEvent, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FileText,
  Loader2,
  RefreshCw,
  RotateCcw,
  Trash2,
  Upload,
} from "lucide-react";
import { deleteDocument, listDocuments, reprocessDocument, uploadDocument } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { usePollWhileProcessing } from "../../lib/hooks";
import type { DocumentSource } from "../../lib/types";

export default function DocumentsPage() {
  const auth = useAuth();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [documents, setDocuments] = useState<DocumentSource[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isUploading, setIsUploading] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (auth.token) {
      refreshDocuments();
    }
  }, [auth.token]);

  async function refreshDocuments() {
    if (!auth.token) {
      return;
    }
    setIsLoading(true);
    try {
      setDocuments(await listDocuments(auth.token));
      setMessage("");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not load documents.");
    } finally {
      setIsLoading(false);
    }
  }

  // Background refresh while ingestion runs: no spinner, keep status messages.
  usePollWhileProcessing(documents, async () => {
    if (!auth.token) {
      return;
    }
    try {
      setDocuments(await listDocuments(auth.token));
    } catch {
      // A failed poll is retried on the next tick.
    }
  });

  async function handleReprocess(id: number) {
    if (!auth.token) {
      return;
    }
    try {
      const updated = await reprocessDocument(auth.token, id);
      setDocuments((current) => current.map((document) => (document.id === id ? updated : document)));
      setMessage("Processing again...");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not retry processing.");
    }
  }

  async function handleUpload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || !auth.token) {
      return;
    }

    setIsUploading(true);
    setMessage(`Uploading ${file.name}...`);
    try {
      await uploadDocument(auth.token, file);
      await refreshDocuments();
      setMessage(`${file.name} uploaded. Status updates automatically while it is processed.`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Upload failed.");
    } finally {
      setIsUploading(false);
    }
  }

  async function handleDelete(id: number) {
    if (!auth.token) {
      return;
    }
    setMessage("Deleting document...");
    try {
      await deleteDocument(auth.token, id);
      setDocuments((current) => current.filter((document) => document.id !== id));
      setMessage("Document deleted.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Delete failed.");
    }
  }

  return (
    <section className="workspace-page">
      <div className="workspace-header">
        <div>
          <p className="eyebrow">Source database</p>
          <h1>Documents</h1>
          <p>Manage uploaded files used by chat, quizzes, flashcards, and mindmaps.</p>
        </div>
        <div className="header-actions">
          <button className="button button-soft" onClick={refreshDocuments}>
            <RefreshCw size={17} />
            Refresh
          </button>
          <button className="button button-dark" onClick={() => fileInputRef.current?.click()}>
            {isUploading ? <Loader2 className="spin" size={17} /> : <Upload size={17} />}
            Upload
          </button>
          <input ref={fileInputRef} type="file" hidden onChange={handleUpload} />
        </div>
      </div>

      {message ? <p className="workspace-status">{message}</p> : null}

      {isLoading ? (
        <div className="empty-state">
          <Loader2 className="spin" size={24} />
          <p>Loading documents...</p>
        </div>
      ) : documents.length > 0 ? (
        <div className="document-grid">
          {documents.map((document) => (
            <article className="document-card" key={document.id}>
              <div className="document-card-top">
                <span className="document-icon">
                  <FileText size={20} />
                </span>
                <StatusBadge status={document.status} />
              </div>
              <h2>{document.title || document.filename || `Document ${document.id}`}</h2>
              <p>
                {document.file_type || "file"} ·{" "}
                {document.chunk_count || document.chunks_count || 0} chunks
              </p>
              <div className="document-meta">
                <span>{document.created_at ? new Date(document.created_at).toLocaleString() : "Recently added"}</span>
              </div>
              {document.status === "failed" && document.error_message ? (
                <p className="document-error">{document.error_message}</p>
              ) : null}
              <div className="document-actions">
                {document.status === "failed" ? (
                  <button className="button button-soft" onClick={() => handleReprocess(document.id)}>
                    <RotateCcw size={16} />
                    Retry
                  </button>
                ) : null}
                <button className="button button-danger" onClick={() => handleDelete(document.id)}>
                  <Trash2 size={16} />
                  Delete
                </button>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <div className="empty-state">
          <FileText size={26} />
          <h2>No documents yet</h2>
          <p>Upload class notes, papers, or textbooks to enable cited tutoring.</p>
          <button className="button button-dark" onClick={() => fileInputRef.current?.click()}>
            <Upload size={17} />
            Upload document
          </button>
        </div>
      )}
    </section>
  );
}

function StatusBadge({ status }: { status?: DocumentSource["status"] }) {
  const normalized = status || "pending";
  const Icon =
    normalized === "completed"
      ? CheckCircle2
      : normalized === "failed"
        ? AlertTriangle
        : Clock;

  return (
    <span className={`status-badge status-${normalized}`}>
      <Icon size={15} />
      {normalized}
    </span>
  );
}
