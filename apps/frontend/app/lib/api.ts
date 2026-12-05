import type {
  ChatApiResponse,
  ChatResult,
  ConversationDetail,
  ConversationListResponse,
  ConversationSummary,
  DocumentListResponse,
  DocumentSource,
  QuizApiResponse,
  QuizMode,
  QuizQuestion,
  TokenResponse,
  User,
} from "./types";

export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1"
).replace(/\/+$/, "");

// Fired on any 401 so AuthProvider can drop an expired or invalid token.
export const UNAUTHORIZED_EVENT = "ai-tutor:unauthorized";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

type RequestOptions = {
  method?: string;
  token?: string | null;
  body?: unknown;
};

/** Turn FastAPI's `detail` (a string or a list of validation errors) into readable text. */
function errorMessage(payload: unknown, fallback: string): string {
  if (!payload || typeof payload !== "object" || !("detail" in payload)) {
    return fallback;
  }
  const detail = (payload as { detail: unknown }).detail;
  if (typeof detail === "string") {
    return detail;
  }
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (item && typeof item === "object" && "msg" in item) {
          const loc = Array.isArray(item.loc) ? item.loc.filter((part: unknown) => part !== "body") : [];
          return loc.length ? `${loc.join(".")}: ${item.msg}` : String(item.msg);
        }
        return String(item);
      })
      .join("; ");
  }
  return fallback;
}

async function request<T>(path: string, { method = "GET", token, body }: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let requestBody: BodyInit | undefined;
  if (body instanceof FormData) {
    requestBody = body;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    requestBody = JSON.stringify(body);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, { method, headers, body: requestBody });

  if (response.status === 204) {
    return undefined as T;
  }

  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && token && typeof window !== "undefined") {
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    }
    throw new ApiError(errorMessage(payload, `Request failed (${response.status})`), response.status);
  }
  return payload as T;
}

// ---------------------------------------------------------------------------
// Auth
// ---------------------------------------------------------------------------

export function login(email: string, password: string) {
  return request<TokenResponse>("/auth/login", { method: "POST", body: { email, password } });
}

export function register(email: string, password: string, fullName: string) {
  return request<TokenResponse>("/auth/register", {
    method: "POST",
    body: { email, password, full_name: fullName },
  });
}

export function getMe(token: string) {
  return request<User>("/auth/me", { token });
}

// ---------------------------------------------------------------------------
// Documents
// ---------------------------------------------------------------------------

function normalizeDocument(document: DocumentSource): DocumentSource {
  // Stored files are named "<uuid4 hex>_<original name>"; show only the original name.
  const filename =
    document.filename ||
    document.file_path
      ?.split(/[\\/]/)
      .pop()
      ?.replace(/^[0-9a-f]{32}_/, "");
  return { ...document, filename };
}

export async function listDocuments(token: string): Promise<DocumentSource[]> {
  const data = await request<DocumentListResponse>("/documents/?page_size=100", { token });
  return (data?.documents || []).map(normalizeDocument);
}

export async function uploadDocument(token: string, file: File, title?: string): Promise<DocumentSource> {
  const form = new FormData();
  form.append("file", file);
  form.append("title", title?.trim() || file.name.replace(/\.[^.]+$/, "") || file.name);
  const document = await request<DocumentSource>("/documents/upload", {
    method: "POST",
    token,
    body: form,
  });
  return normalizeDocument(document);
}

export function deleteDocument(token: string, documentId: number) {
  return request<void>(`/documents/${documentId}`, { method: "DELETE", token });
}

export async function reprocessDocument(token: string, documentId: number): Promise<DocumentSource> {
  const document = await request<DocumentSource>(`/documents/${documentId}/reprocess`, {
    method: "POST",
    token,
  });
  return normalizeDocument(document);
}

// ---------------------------------------------------------------------------
// Chat
// ---------------------------------------------------------------------------

export async function listConversations(token: string): Promise<ConversationSummary[]> {
  const data = await request<ConversationListResponse>("/chat/conversations?page_size=30", { token });
  return data?.conversations || [];
}

export function getConversation(token: string, conversationId: number) {
  return request<ConversationDetail>(`/chat/conversations/${conversationId}`, { token });
}

export async function sendChatMessage(
  token: string,
  message: string,
  documentIds: number[],
  conversationId: number | null,
): Promise<ChatResult> {
  const data = await request<ChatApiResponse>("/chat/", {
    method: "POST",
    token,
    body: {
      message,
      document_ids: documentIds,
      conversation_id: conversationId,
      stream: false,
    },
  });
  return {
    message: {
      id: String(data.message_id),
      role: "assistant",
      content: data.content,
      createdAt: new Date().toISOString(),
      citations: data.citations || [],
    },
    citations: data.citations || [],
    conversationId: data.conversation_id ?? null,
  };
}

// ---------------------------------------------------------------------------
// Quiz
// ---------------------------------------------------------------------------

export async function generateQuiz(
  token: string,
  documentIds: number[],
  mode: QuizMode,
  topic = "Selected documents",
): Promise<QuizQuestion[]> {
  const data = await request<QuizApiResponse>("/quiz/generate", {
    method: "POST",
    token,
    body: { topic, document_ids: documentIds, question_count: 5, question_type: mode },
  });
  return data?.questions || [];
}
