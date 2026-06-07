"use client";

import Link from "next/link";
import type { Route } from "next";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  BookOpenCheck,
  FileText,
  GraduationCap,
  Layers,
  LogOut,
  Menu,
  MessageSquare,
  Network,
  Settings,
  X,
} from "lucide-react";
import { listConversations } from "../lib/api";
import { useAuth } from "../lib/auth";
import type { ConversationSummary } from "../lib/types";

const navItems: Array<{ href: Route; label: string; icon: typeof MessageSquare }> = [
  { href: "/app/chat", label: "Chat", icon: MessageSquare },
  { href: "/app/documents", label: "Documents", icon: FileText },
  { href: "/app/quizzes", label: "Quizzes", icon: BookOpenCheck },
  { href: "/app/flashcards", label: "Flashcards", icon: Layers },
  { href: "/app/mindmaps", label: "Mindmaps", icon: Network },
  { href: "/app/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const auth = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [recentThreads, setRecentThreads] = useState<ConversationSummary[]>([]);
  const [historyError, setHistoryError] = useState("");

  useEffect(() => {
    if (!auth.isLoading && !auth.token) {
      router.replace("/login");
    }
  }, [auth.isLoading, auth.token, router]);

  useEffect(() => {
    if (!auth.token) {
      setRecentThreads([]);
      return;
    }

    refreshHistory();

    function handleConversationUpdate() {
      refreshHistory();
    }

    window.addEventListener("ai-tutor:conversation-updated", handleConversationUpdate);
    return () => {
      window.removeEventListener("ai-tutor:conversation-updated", handleConversationUpdate);
    };
  }, [auth.token]);

  async function refreshHistory() {
    if (!auth.token) {
      return;
    }

    try {
      const conversations = await listConversations(auth.token);
      setRecentThreads(conversations);
      setHistoryError("");
    } catch {
      setHistoryError("Could not load chat history.");
    }
  }

  if (auth.isLoading || !auth.token) {
    return (
      <main className="loading-screen">
        <span className="brand-glyph">
          <GraduationCap size={22} />
        </span>
        <p>Loading your study workspace...</p>
      </main>
    );
  }

  function handleLogout() {
    auth.logout();
    router.push("/");
  }

  return (
    <div className="app-shell">
      <button
        className="mobile-menu-button"
        onClick={() => setMobileOpen(true)}
        aria-label="Open navigation"
      >
        <Menu size={20} />
      </button>

      <aside className={`app-sidebar ${mobileOpen ? "is-open" : ""}`}>
        <div className="sidebar-top">
          <Link href="/app/chat" className="brand-mark app-brand">
            <span className="brand-glyph">
              <GraduationCap size={18} />
            </span>
            <span>AI Tutor</span>
          </Link>
          <button
            className="icon-button sidebar-close"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
          >
            <X size={18} />
          </button>
        </div>

        <Link href="/app/chat" className="new-chat-button">
          <MessageSquare size={18} />
          New chat
        </Link>

        <nav className="app-nav" aria-label="Application navigation">
          {navItems.map((item) => {
            const isActive = pathname === item.href;
            return (
              <Link
                href={item.href}
                className={isActive ? "active" : ""}
                key={item.href}
                onClick={() => setMobileOpen(false)}
              >
                <item.icon size={18} />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="sidebar-history">
          <p>Recent chats</p>
          {recentThreads.length > 0 ? (
            recentThreads.map((thread) => (
              <Link
                href={`/app/chat?conversation_id=${thread.id}` as Route}
                key={thread.id}
                onClick={() => setMobileOpen(false)}
                title={thread.title}
              >
                <span>{thread.title}</span>
                <small>
                  {thread.message_count} messages ·{" "}
                  {new Date(thread.updated_at).toLocaleDateString()}
                </small>
              </Link>
            ))
          ) : (
            <span className="sidebar-history-empty">
              {historyError || "No chats yet"}
            </span>
          )}
        </div>

        <div className="account-box">
          <div className="account-avatar">{auth.user?.email?.[0]?.toUpperCase() || "U"}</div>
          <div>
            <strong>{auth.user?.full_name || "Study account"}</strong>
            <span>{auth.user?.email}</span>
          </div>
          <button className="icon-button" onClick={handleLogout} aria-label="Log out">
            <LogOut size={17} />
          </button>
        </div>
      </aside>

      {mobileOpen ? <button className="sidebar-scrim" onClick={() => setMobileOpen(false)} /> : null}
      <main className="app-main">{children}</main>
    </div>
  );
}
