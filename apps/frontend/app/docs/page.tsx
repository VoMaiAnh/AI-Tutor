import Link from "next/link";
import {
  ArrowRight,
  BookOpen,
  FileUp,
  GraduationCap,
  MessageSquareText,
  Network,
  Sparkles,
} from "lucide-react";

const sections = [
  {
    title: "Local setup",
    body: "Start PostgreSQL, Redis, Qdrant, SearXNG, and Ollama from Docker Compose, then run the backend and frontend dev servers.",
    items: [
      "Install backend dependencies in the Python virtual environment.",
      "Create the lightweight Qwen3 Ollama model and pull nomic-embed-text.",
      "Run FastAPI on port 8000 and Next.js on port 3000.",
    ],
  },
  {
    title: "Using sources",
    body: "Sources belong to your account and can be selected from chat, documents, quizzes, flashcards, and mindmaps.",
    items: [
      "Upload PDF, TXT, Markdown, DOCX, or other supported files.",
      "Wait until ingestion finishes before expecting cited retrieval.",
      "Mention specific documents from the chat composer source picker.",
    ],
  },
  {
    title: "Study workflow",
    body: "Use chat for exploration, then convert the same material into active recall tools.",
    items: [
      "Ask for explanations, summaries, study plans, and source-grounded answers.",
      "Generate Q&A or multiple-choice revision quizzes.",
      "Prepare flashcards and mindmaps once their backend endpoints are added.",
    ],
  },
];

export default function DocsPage() {
  return (
    <main className="public-page docs-page">
      <header className="public-nav">
        <Link href="/" className="brand-mark">
          <span className="brand-glyph">
            <GraduationCap size={20} />
          </span>
          <span>AI Tutor</span>
        </Link>
        <nav className="public-nav-links">
          <Link href="/login">Log in</Link>
          <Link href="/signup" className="button button-dark">
            Start studying
          </Link>
        </nav>
      </header>

      <section className="docs-hero">
        <p className="eyebrow">Documentation</p>
        <h1>Set up your tutor, add sources, and study from cited answers.</h1>
        <p>
          This page documents the current MVP frontend and the backend contracts
          it uses or expects for the next feature wave.
        </p>
      </section>

      <section className="docs-layout">
        <aside className="docs-toc">
          <a href="#setup">Setup</a>
          <a href="#sources">Sources</a>
          <a href="#study">Study tools</a>
          <a href="#planned">Planned APIs</a>
        </aside>
        <div className="docs-content">
          {sections.map((section, index) => (
            <article
              className="docs-section"
              id={index === 0 ? "setup" : index === 1 ? "sources" : "study"}
              key={section.title}
            >
              <h2>{section.title}</h2>
              <p>{section.body}</p>
              <ul>
                {section.items.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </article>
          ))}

          <article className="docs-section" id="planned">
            <h2>Frontend feature contracts</h2>
            <p>
              The redesigned frontend includes polished shells for features that
              still need backend endpoints.
            </p>
            <div className="contract-grid">
              <span>
                <MessageSquareText size={18} /> GET /conversations
              </span>
              <span>
                <FileUp size={18} /> POST /documents/url
              </span>
              <span>
                <BookOpen size={18} /> POST /flashcards/generate
              </span>
              <span>
                <Network size={18} /> POST /mindmaps/generate
              </span>
              <span>
                <Sparkles size={18} /> POST /auth/forgot-password
              </span>
            </div>
          </article>
        </div>
      </section>

      <section className="docs-cta">
        <h2>Ready to try the app shell?</h2>
        <Link href="/signup" className="button button-dark button-large">
          Create account <ArrowRight size={18} />
        </Link>
      </section>
    </main>
  );
}
