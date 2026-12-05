"use client";

import { ChangeEvent, FormEvent, Suspense, useEffect, useMemo, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  BookOpen,
  Loader2,
  PanelRightOpen,
  Plus,
  RefreshCw,
  Send,
  Sparkles,
  Upload,
  X,
} from "lucide-react";
import { Markdown } from "../../components/Markdown";
import { getConversation, listDocuments, sendChatMessage, uploadDocument } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { usePollWhileProcessing } from "../../lib/hooks";
import type { ChatMessage, Citation, DocumentSource } from "../../lib/types";

const starterMessages: ChatMessage[] = [
  {
    id: "welcome",
    role: "assistant",
    content:
      "Hi, I'm your language tutor. Ask me about vocabulary or grammar, or write in the language you're learning and I'll correct it. To work from your own material, select documents under **Sources**.",
    createdAt: new Date().toISOString(),
    citations: [],
  },
];

function citationTitle(citation: Citation, index: number) {
  return citation.document_title || citation.filename || `Source ${index + 1}`;
}

function citationExcerpt(citation: Citation) {
  return citation.content || citation.excerpt || citation.text || "";
}

function citationLocation(citation: Citation) {
  const parts = [];
  if (citation.page_number) {
    parts.push(`Page ${citation.page_number}`);
  }
  if (citation.section) {
    parts.push(citation.section);
  }
  if (typeof citation.score === "number") {
    parts.push(`${Math.round(citation.score * 100)}% match`);
  }
  return parts.join(" · ") || "Retrieved source";
}

export default function ChatPage() {
  return (
    <Suspense fallback={<section className="chat-workspace">Loading chat...</section>}>
      <ChatPageContent />
    </Suspense>
  );
}

function ChatPageContent() {
  const auth = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [documents, setDocuments] = useState<DocumentSource[]>([]);
  const [selectedDocumentIds, setSelectedDocumentIds] = useState<number[]>([]);
  const [messages, setMessages] = useState<ChatMessage[]>(starterMessages);
  const [activeConversationId, setActiveConversationId] = useState<number | null>(null);
  const [input, setInput] = useState("");
  const [status, setStatus] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [sourceMenuOpen, setSourceMenuOpen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(true);
  const [citations, setCitations] = useState<Citation[]>([]);

  const selectedDocuments = useMemo(
    () =>
      Array.isArray(documents)
        ? documents.filter((document) => selectedDocumentIds.includes(document.id))
        : [],
    [documents, selectedDocumentIds],
  );

  useEffect(() => {
    if (auth.token) {
      refreshDocuments();
    }
  }, [auth.token]);

  useEffect(() => {
    if (!auth.token) {
      return;
    }

    const rawConversationId = searchParams.get("conversation_id");
    const conversationId = rawConversationId ? Number(rawConversationId) : null;
    if (!conversationId || Number.isNaN(conversationId)) {
      setActiveConversationId(null);
      setMessages(starterMessages);
      setSelectedDocumentIds([]);
      setCitations([]);
      setStatus("");
      return;
    }

    loadConversation(conversationId);
  }, [auth.token, searchParams]);

  async function loadConversation(conversationId: number) {
    if (!auth.token) {
      return;
    }

    setStatus("Loading conversation...");
    try {
      const conversation = await getConversation(auth.token, conversationId);
      const loadedMessages = conversation.messages.map((message) => ({
        id: String(message.id),
        role: message.role,
        content: message.content,
        createdAt: message.created_at,
        citations: message.citations || [],
      }));
      const latestCitations =
        [...loadedMessages].reverse().find((message) => message.citations?.length)
          ?.citations || [];

      setActiveConversationId(conversation.id);
      setSelectedDocumentIds(conversation.document_ids || []);
      setMessages(loadedMessages.length > 0 ? loadedMessages : starterMessages);
      setCitations(latestCitations);
      setStatus("");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not load conversation.");
    }
  }

  async function refreshDocuments() {
    if (!auth.token) {
      return;
    }

    try {
      const nextDocuments = await listDocuments(auth.token);
      setDocuments(nextDocuments);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not load documents.");
    }
  }

  usePollWhileProcessing(documents, refreshDocuments);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!auth.token || !input.trim() || isSending) {
      return;
    }

    const userMessage: ChatMessage = {
      id: crypto.randomUUID(),
      role: "user",
      content: input.trim(),
      createdAt: new Date().toISOString(),
    };
    setMessages((current) => [...current, userMessage]);
    setInput("");
    setIsSending(true);
    setStatus("");

    try {
      const response = await sendChatMessage(
        auth.token,
        userMessage.content,
        selectedDocumentIds,
        activeConversationId,
      );
      setMessages((current) => [...current, response.message]);
      setCitations(response.citations);
      if (response.conversationId) {
        setActiveConversationId(response.conversationId);
        if (!activeConversationId) {
          router.replace(`/app/chat?conversation_id=${response.conversationId}`);
        }
      }
      window.dispatchEvent(new Event("ai-tutor:conversation-updated"));
      if (response.citations.length > 0) {
        setDrawerOpen(true);
      }
    } catch (error) {
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content:
            error instanceof Error
              ? `I could not reach the tutor backend: ${error.message}`
              : "I could not reach the tutor backend.",
          createdAt: new Date().toISOString(),
        },
      ]);
    } finally {
      setIsSending(false);
    }
  }

  async function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || !auth.token) {
      return;
    }

    setStatus(`Uploading ${file.name}...`);
    try {
      const uploaded = await uploadDocument(auth.token, file);
      await refreshDocuments();
      if (uploaded.id) {
        setSelectedDocumentIds((current) => Array.from(new Set([...current, uploaded.id])));
      }
      setStatus(`${file.name} uploaded and selected. It can be used once its status is "completed".`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Upload failed.");
    }
  }

  function toggleDocument(id: number) {
    setSelectedDocumentIds((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    );
  }

  return (
    <section className="chat-workspace">
      <div className="chat-header">
        <div>
          <p className="eyebrow">AI Tutor Chat</p>
          <h1>Practise with your tutor.</h1>
        </div>
        <button className="button button-soft" onClick={() => setDrawerOpen((value) => !value)}>
          <PanelRightOpen size={17} />
          Sources
        </button>
      </div>

      <div className={`chat-grid ${drawerOpen ? "with-drawer" : ""}`}>
        <div className="conversation-panel">
          <div className="selected-source-strip">
            <BookOpen size={17} />
            {selectedDocuments.length > 0 ? (
              selectedDocuments.map((document) => (
                <button key={document.id} onClick={() => toggleDocument(document.id)}>
                  @{document.title || document.filename || `Document ${document.id}`}
                  <X size={14} />
                </button>
              ))
            ) : (
              <span>No document selected. The tutor answers from its own knowledge.</span>
            )}
          </div>

          <div className="message-list">
            {messages.map((message) => (
              <article className={`message ${message.role}`} key={message.id}>
                <div className="message-avatar">
                  {message.role === "assistant" ? <Sparkles size={17} /> : "You"}
                </div>
                <div className="message-bubble">
                  {message.role === "assistant" ? (
                    <Markdown>{message.content}</Markdown>
                  ) : (
                    <p>{message.content}</p>
                  )}
                  {message.citations?.length ? (
                    <div className="citation-chip-row" aria-label="Answer citations">
                      {message.citations.slice(0, 4).map((citation, index) => (
                        <button
                          key={`${citation.document_id || "doc"}-${index}`}
                          onClick={() => {
                            setCitations(message.citations || []);
                            setDrawerOpen(true);
                          }}
                          title={citationExcerpt(citation)}
                        >
                          <span>[{index + 1}]</span>
                          {citationTitle(citation, index)}
                          {citation.page_number ? <small>p.{citation.page_number}</small> : null}
                        </button>
                      ))}
                    </div>
                  ) : null}
                </div>
              </article>
            ))}
            {isSending ? (
              <article className="message assistant">
                <div className="message-avatar">
                  <Sparkles size={17} />
                </div>
                <div className="message-bubble typing">
                  <Loader2 className="spin" size={17} />
                  {selectedDocumentIds.length > 0 ? "Reading selected sources..." : "Thinking..."}
                </div>
              </article>
            ) : null}
          </div>

          {status ? <p className="workspace-status">{status}</p> : null}

          <form className="chat-composer" onSubmit={handleSubmit}>
            <input ref={fileInputRef} type="file" hidden onChange={handleFileChange} />
            <div className="source-menu-wrap">
              <button
                type="button"
                className="composer-icon"
                onClick={() => setSourceMenuOpen((value) => !value)}
                aria-label="Open source menu"
              >
                <Plus size={22} />
              </button>
              {sourceMenuOpen ? (
                <div className="source-menu">
                  <button type="button" onClick={() => fileInputRef.current?.click()}>
                    <Upload size={17} /> Upload document
                  </button>
                  <button type="button" onClick={refreshDocuments}>
                    <RefreshCw size={17} /> Refresh sources
                  </button>
                </div>
              ) : null}
            </div>
            <input
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder="Ask about a word, a grammar point, or write a sentence to check..."
            />
            <button className="send-button" disabled={isSending || !input.trim()} aria-label="Send">
              {isSending ? <Loader2 className="spin" size={18} /> : <Send size={18} />}
            </button>
          </form>
        </div>

        {drawerOpen ? (
          <aside className="source-drawer">
            <div className="drawer-header">
              <div>
                <p className="eyebrow">Sources</p>
                <h2>Documents and citations</h2>
              </div>
              <button className="icon-button" onClick={() => setDrawerOpen(false)}>
                <X size={17} />
              </button>
            </div>

            <div className="drawer-section">
              <div className="drawer-section-title">
                <h3>Select documents</h3>
                <button onClick={refreshDocuments}>Refresh</button>
              </div>
              <div className="document-picker">
                {documents.length > 0 ? (
                  documents.map((document) => (
                    <label key={document.id}>
                      <input
                        type="checkbox"
                        checked={selectedDocumentIds.includes(document.id)}
                        onChange={() => toggleDocument(document.id)}
                      />
                      <span>
                        {document.title || document.filename || `Document ${document.id}`}
                        <small>{document.status || "unknown"}</small>
                      </span>
                    </label>
                  ))
                ) : (
                  <p className="empty-copy">Upload a document to start source-grounded chat.</p>
                )}
              </div>
            </div>

            <div className="drawer-section">
              <h3>Latest citations</h3>
              {citations.length > 0 ? (
                citations.map((citation, index) => {
                  const excerpt = citationExcerpt(citation);
                  return (
                    <article className="citation-card" key={`${citation.chunk_id || index}-${index}`}>
                      <strong>
                        [{index + 1}] {citationTitle(citation, index)}
                      </strong>
                      <p>
                        {excerpt
                          ? excerpt
                          : "This citation did not include excerpt text in the API response."}
                      </p>
                      <span>{citationLocation(citation)}</span>
                    </article>
                  );
                })
              ) : (
                <p className="empty-copy">Citations from answers will appear here.</p>
              )}
            </div>
          </aside>
        ) : null}
      </div>
    </section>
  );
}
