"use client";

import { Database, KeyRound, Server, UserRound } from "lucide-react";
import { API_BASE_URL } from "../../lib/api";
import { useAuth } from "../../lib/auth";

export default function SettingsPage() {
  const auth = useAuth();

  return (
    <section className="workspace-page">
      <div className="workspace-header">
        <div>
          <p className="eyebrow">Settings</p>
          <h1>Workspace preferences</h1>
          <p>Review account state and local backend configuration for this MVP.</p>
        </div>
      </div>

      <div className="settings-grid">
        <article className="settings-card">
          <UserRound size={22} />
          <h2>Account</h2>
          <p>{auth.user?.full_name || "Study account"}</p>
          <span>{auth.user?.email}</span>
        </article>
        <article className="settings-card">
          <Server size={22} />
          <h2>Backend API</h2>
          <p>{API_BASE_URL}</p>
          <span>Used for auth, documents, chat, and quiz routes.</span>
        </article>
        <article className="settings-card">
          <Database size={22} />
          <h2>Source storage</h2>
          <p>PostgreSQL + Qdrant</p>
          <span>Documents stay backend-owned; frontend manages selection.</span>
        </article>
        <article className="settings-card">
          <KeyRound size={22} />
          <h2>Auth storage</h2>
          <p>localStorage JWT</p>
          <span>Replace with httpOnly cookies when the backend supports sessions.</span>
        </article>
      </div>
    </section>
  );
}
