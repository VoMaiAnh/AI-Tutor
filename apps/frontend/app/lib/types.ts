// Shapes returned by the FastAPI backend (see apps/backend/api/schemas.py),
// plus UI-only types for pages whose endpoints are not built yet.

export type User = {
  id: number;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type TokenResponse = {
  access_token: string;
  token_type: string;
  expires_in: number;
};

export type DocumentStatus = "pending" | "processing" | "completed" | "failed";

export type DocumentSource = {
  id: number;
  user_id?: number;
  title?: string;
  description?: string | null;
  tags?: string[];
  filename?: string;
  file_path?: string;
  file_size?: number;
  file_type?: string;
  status?: DocumentStatus;
  chunk_count?: number;
  chunks_count?: number;
  error_message?: string | null;
  created_at?: string;
  updated_at?: string;
};

export type DocumentListResponse = {
  documents: DocumentSource[];
  total: number;
  page: number;
  page_size: number;
};

export type Citation = {
  chunk_id?: string;
  document_id?: number;
  document_title?: string;
  filename?: string;
  page_number?: number | null;
  section?: string | null;
  content?: string;
  excerpt?: string;
  text?: string;
  score?: number;
};

export type MessageRole = "user" | "assistant" | "system";

export type ChatMessage = {
  id: string;
  role: MessageRole;
  content: string;
  createdAt: string;
  citations?: Citation[];
};

export type ChatApiResponse = {
  message_id: number;
  conversation_id: number;
  content: string;
  citations: Citation[];
  sources: Array<Record<string, string>>;
  metadata?: Record<string, unknown> | null;
};

export type ChatResult = {
  message: ChatMessage;
  citations: Citation[];
  conversationId: number | null;
};

export type ConversationSummary = {
  id: number;
  user_id: number;
  title: string;
  document_ids: number[];
  message_count: number;
  created_at: string;
  updated_at: string;
};

export type ConversationListResponse = {
  conversations: ConversationSummary[];
  total: number;
  page: number;
  page_size: number;
};

export type ConversationMessage = {
  id: number;
  conversation_id: number;
  role: MessageRole;
  content: string;
  citations: Citation[];
  metadata?: Record<string, unknown> | null;
  created_at: string;
};

export type ConversationDetail = ConversationSummary & {
  messages: ConversationMessage[];
};

// Matches the backend QuestionType enum.
export type QuizMode = "open_ended" | "multiple_choice";

export type QuizQuestion = {
  id?: string;
  type?: "open_ended" | "multiple_choice";
  bloom_level?: string;
  question: string;
  options?: string[];
  correct_index?: number | null;
  explanation?: string | null;
  rubric?: string[];
};

export type QuizApiResponse = {
  quiz_id: number;
  questions: QuizQuestion[];
  metadata?: Record<string, unknown> | null;
};

export type Flashcard = {
  id: string;
  front: string;
  back: string;
  explanation?: string;
};

export type MindmapNode = {
  id: string;
  label: string;
};

export type MindmapEdge = {
  id: string;
  source: string;
  target: string;
  label?: string;
};

export type MindmapGraph = {
  nodes: MindmapNode[];
  edges: MindmapEdge[];
};
