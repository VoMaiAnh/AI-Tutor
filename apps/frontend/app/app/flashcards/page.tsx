"use client";

import { useEffect, useState } from "react";
import { Layers, LockKeyhole, Sparkles } from "lucide-react";
import { listDocuments } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import type { DocumentSource, Flashcard } from "../../lib/types";

const demoCards: Flashcard[] = [
  {
    id: "demo-1",
    front: "What is source-grounded tutoring?",
    back: "A tutoring flow where answers are generated from selected documents and supported by citations.",
    explanation: "The backend will later generate these cards from real chunks.",
  },
  {
    id: "demo-2",
    front: "Why use active recall?",
    back: "It forces retrieval from memory, which is more useful than passive rereading for revision.",
  },
];

export default function FlashcardsPage() {
  const auth = useAuth();
  const [documents, setDocuments] = useState<DocumentSource[]>([]);
  const [topic, setTopic] = useState("");
  const [selectedDocumentIds, setSelectedDocumentIds] = useState<number[]>([]);

  useEffect(() => {
    if (auth.token) {
      listDocuments(auth.token).then(setDocuments).catch(() => setDocuments([]));
    }
  }, [auth.token]);

  function toggleDocument(id: number) {
    setSelectedDocumentIds((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    );
  }

  return (
    <section className="workspace-page">
      <div className="workspace-header">
        <div>
          <p className="eyebrow">Flashcards</p>
          <h1>Turn material into memory prompts.</h1>
          <p>Frontend shell for `POST /flashcards/generate` with source-aware card design.</p>
        </div>
        <button className="button button-dark" disabled>
          <LockKeyhole size={17} />
          Backend pending
        </button>
      </div>

      <div className="tool-layout">
        <aside className="tool-config">
          <h2>Card setup</h2>
          <label>
            Topic focus
            <input
              value={topic}
              onChange={(event) => setTopic(event.target.value)}
              placeholder="e.g. internal validity"
            />
          </label>
          <div className="mini-source-list">
            {documents.length > 0 ? (
              documents.map((document) => (
                <label key={document.id}>
                  <input
                    type="checkbox"
                    checked={selectedDocumentIds.includes(document.id)}
                    onChange={() => toggleDocument(document.id)}
                  />
                  {document.title || document.filename || `Document ${document.id}`}
                </label>
              ))
            ) : (
              <p className="empty-copy">Sources will appear here after upload.</p>
            )}
          </div>
        </aside>

        <div className="flashcard-grid">
          {demoCards.map((card) => (
            <article className="flashcard" key={card.id}>
              <span>
                <Layers size={16} />
                Front
              </span>
              <h2>{card.front}</h2>
              <div className="flashcard-back">
                <span>
                  <Sparkles size={16} />
                  Back
                </span>
                <p>{card.back}</p>
                {card.explanation ? <small>{card.explanation}</small> : null}
              </div>
            </article>
          ))}
          <article className="empty-card">
            <h2>Future generation contract</h2>
            <p>
              The backend should return front, back, explanation, and source
              citation fields so each card can be traced to the uploaded material.
            </p>
          </article>
        </div>
      </div>
    </section>
  );
}
