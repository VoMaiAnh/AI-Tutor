"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { ArrowRight, GraduationCap, Loader2 } from "lucide-react";
import { useAuth } from "../lib/auth";

type AuthFormProps = {
  mode: "login" | "signup";
};

export function AuthForm({ mode }: AuthFormProps) {
  const router = useRouter();
  const auth = useAuth();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const isSignup = mode === "signup";

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setIsSubmitting(true);

    try {
      const normalizedEmail = email.trim().toLowerCase();
      const normalizedFullName = fullName.trim();

      if (isSignup) {
        await auth.signup(normalizedEmail, password, normalizedFullName);
      } else {
        await auth.login(normalizedEmail, password);
      }
      router.push("/app/chat");
    } catch (err) {
      const message = err instanceof Error ? err.message : "Authentication failed.";
      setError(
        message === "Failed to fetch"
          ? "The browser could not reach the backend. Check that FastAPI is running on http://localhost:8000 and that CORS allows this frontend origin."
          : message,
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-panel">
        <Link href="/" className="brand-mark">
          <span className="brand-glyph">
            <GraduationCap size={20} />
          </span>
          <span>AI Tutor</span>
        </Link>
        <div className="auth-heading">
          <p className="eyebrow">{isSignup ? "Create your space" : "Welcome back"}</p>
          <h1>{isSignup ? "Start a personal study workspace." : "Log in to keep studying."}</h1>
          <p>
            {isSignup
              ? "Your documents, chats, and revision tools stay organized under your account."
              : "Continue with your uploaded sources, chats, quizzes, flashcards, and maps."}
          </p>
        </div>

        <form className="auth-form" onSubmit={handleSubmit}>
          {isSignup ? (
            <label>
              Full name
              <input
                autoComplete="name"
                value={fullName}
                onChange={(event) => setFullName(event.target.value)}
                placeholder="Your name"
              />
            </label>
          ) : null}
          <label>
            Email
            <input
              autoComplete="email"
              type="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="you@example.com"
            />
          </label>
          <label>
            Password
            <input
              autoComplete={isSignup ? "new-password" : "current-password"}
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="At least 8 characters"
            />
          </label>

          {error ? <p className="form-error">{error}</p> : null}

          <button className="button button-dark button-full" disabled={isSubmitting}>
            {isSubmitting ? <Loader2 className="spin" size={18} /> : null}
            {isSignup ? "Create account" : "Log in"}
            {!isSubmitting ? <ArrowRight size={18} /> : null}
          </button>
        </form>

        <div className="auth-links">
          {isSignup ? (
            <p>
              Already have an account? <Link href="/login">Log in</Link>
            </p>
          ) : (
            <>
              <Link href="/forgot-password">Forgot password?</Link>
              <p>
                New to AI Tutor? <Link href="/signup">Create account</Link>
              </p>
            </>
          )}
        </div>
      </section>
      <aside className="auth-aside">
        <div className="auth-preview">
          <p>Source-ready answers</p>
          <h2>Ask from your own uploaded material.</h2>
          <span>Lecture 04</span>
          <span>Research paper</span>
          <span>Course notes</span>
        </div>
      </aside>
    </main>
  );
}
