import Link from "next/link";
import {
  ArrowRight,
  BookOpen,
  Brain,
  CheckCircle2,
  FileText,
  GraduationCap,
  Layers,
  LockKeyhole,
  MessageSquare,
  Network,
  Sparkles,
} from "lucide-react";

const highlights = [
  {
    icon: FileText,
    title: "Document-grounded tutoring",
    body: "Upload class notes, papers, and PDFs, then ask questions with answers tied back to your sources.",
  },
  {
    icon: CheckCircle2,
    title: "Citations by default",
    body: "Every serious answer can surface supporting excerpts so students can verify what the tutor used.",
  },
  {
    icon: Brain,
    title: "Study modes",
    body: "Move from chat into revision quizzes, flashcards, and mindmaps without leaving the workspace.",
  },
  {
    icon: LockKeyhole,
    title: "Local-first friendly",
    body: "Built for a lightweight local stack with PostgreSQL, Qdrant, Ollama, and small local models.",
  },
];

const workflow = [
  "Create an account for your personal study space.",
  "Upload documents or select existing sources from chat.",
  "Ask the tutor for explanations, summaries, and cited reasoning.",
  "Generate quizzes, flashcards, and concept maps from the same material.",
];

export default function LandingPage() {
  return (
    <main className="public-page">
      <header className="public-nav">
        <Link href="/" className="brand-mark" aria-label="AI Tutor home">
          <span className="brand-glyph">
            <GraduationCap size={20} />
          </span>
          <span>AI Tutor</span>
        </Link>
        <nav className="public-nav-links" aria-label="Primary navigation">
          <Link href="/docs">Docs</Link>
          <Link href="/login">Log in</Link>
          <Link href="/signup" className="button button-dark">
            Start studying
          </Link>
        </nav>
      </header>

      <section className="landing-hero">
        <div className="hero-copy">
          <p className="eyebrow">Private study workspace for cited AI tutoring</p>
          <h1>AI Tutor that studies from your own sources.</h1>
          <p className="hero-lede">
            Build a personal learning assistant that can read your documents,
            answer with citations, and turn source material into revision tools.
          </p>
          <div className="hero-actions">
            <Link href="/signup" className="button button-dark button-large">
              Start studying <ArrowRight size={18} />
            </Link>
            <Link href="/docs" className="button button-soft button-large">
              Read documentation
            </Link>
          </div>
        </div>

        <div className="workspace-visual" aria-label="AI Tutor workspace preview">
          <div className="visual-sidebar">
            <span />
            <span />
            <span />
          </div>
          <div className="visual-main">
            <div className="visual-topbar">
              <span>Research Methods</span>
              <span className="visual-pill">3 sources</span>
            </div>
            <div className="visual-message user">Explain internal validity using my notes.</div>
            <div className="visual-message assistant">
              <strong>Internal validity</strong> asks whether the study design
              supports a causal conclusion. Your lecture notes emphasize
              random assignment, control groups, and confound reduction.
              <div className="visual-citations">
                <span>Lecture 04</span>
                <span>Chapter 2</span>
              </div>
            </div>
            <div className="visual-composer">
              <PlusIcon />
              <span>Ask about uploaded sources...</span>
              <Sparkles size={18} />
            </div>
          </div>
          <div className="visual-drawer">
            <p>Source panel</p>
            <div />
            <div />
            <div />
          </div>
        </div>
      </section>

      <section className="feature-grid" aria-label="AI Tutor capabilities">
        {highlights.map((item) => (
          <article className="feature-card" key={item.title}>
            <item.icon size={22} />
            <h2>{item.title}</h2>
            <p>{item.body}</p>
          </article>
        ))}
      </section>

      <section className="split-band">
        <div>
          <p className="eyebrow">How it works</p>
          <h2>One workflow for reading, asking, and revising.</h2>
        </div>
        <ol className="workflow-list">
          {workflow.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ol>
      </section>

      <section className="tool-strip" aria-label="Study tools">
        <div>
          <MessageSquare size={20} />
          <span>Chat</span>
        </div>
        <div>
          <BookOpen size={20} />
          <span>Revision quizzes</span>
        </div>
        <div>
          <Layers size={20} />
          <span>Flashcards</span>
        </div>
        <div>
          <Network size={20} />
          <span>Mindmaps</span>
        </div>
      </section>
    </main>
  );
}

function PlusIcon() {
  return (
    <span className="visual-plus" aria-hidden="true">
      +
    </span>
  );
}
