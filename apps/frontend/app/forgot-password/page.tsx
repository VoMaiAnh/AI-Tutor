"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";
import { ArrowLeft, Mail } from "lucide-react";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [submitted, setSubmitted] = useState(false);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitted(true);
  }

  return (
    <main className="auth-page auth-page-centered">
      <section className="auth-panel auth-panel-small">
        <Link href="/login" className="inline-link">
          <ArrowLeft size={16} /> Back to login
        </Link>
        <div className="auth-heading">
          <p className="eyebrow">Account recovery</p>
          <h1>Request reset instructions.</h1>
          <p>
            Password email delivery is backend-pending. This page is ready for
            the future `/auth/forgot-password` endpoint.
          </p>
        </div>
        {submitted ? (
          <div className="success-box">
            <Mail size={22} />
            <div>
              <h2>Request received</h2>
              <p>
                If an account exists for {email}, reset instructions would be
                sent when email support is enabled.
              </p>
            </div>
          </div>
        ) : (
          <form className="auth-form" onSubmit={handleSubmit}>
            <label>
              Email
              <input
                type="email"
                required
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="you@example.com"
              />
            </label>
            <button className="button button-dark button-full">Request instructions</button>
          </form>
        )}
      </section>
    </main>
  );
}
