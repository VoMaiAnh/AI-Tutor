# Improvement Plan

This plan collects the fixes and suggestions from the code review of December 2026.
Its goal is to turn Lumira from a general "chat with your documents" app into a
local, easy-to-run tutor for language learning: vocabulary, grammar revision and
generated exercises.

Items are grouped by phase. Each one names the affected files, the problem and the
suggested fix. Tick the boxes as work lands.

## Status

_Last updated: 2026-12-05_

| Phase                                   | Status                                                     |
| --------------------------------------- | ---------------------------------------------------------- |
| 0. Make the repository runnable         | ✅ Done (frontend build still to be checked, see 0.5)      |
| 1. Bug fixes                            | ✅ Done: 17 of 17 (frontend build and chat streaming UI open) |
| 2. Easier install and run               | ⬜ Not started                                              |
| 3. Language-learning features           | ⬜ Not started                                              |
| 4. Testing                              | 🟡 40 backend tests; frontend checks not set up             |

### Changelog

- **2026-12-05, Phase 1:** all 17 bug fixes: language-tutor prompt, chat
  history via `/api/chat`, thinking disabled and filtered, outage fallbacks,
  robust streaming, non-blocking ingestion, restart recovery and a reprocess
  endpoint, encoding and CJK chunking fixes, `bge-m3` embeddings, streamed
  uploads, Markdown replies, working quiz options, document status polling, and
  safer config defaults. 33 tests added (40 total). Not yet committed. See
  [Upgrading to Phase 1](#upgrading-to-phase-1) before running.
- **2026-12-05, Phase 0:** fixed `.gitignore`; rebuilt the backend ORM models and
  the frontend `lib` modules; added smoke tests; required `sqlalchemy[asyncio]`
  in `pyproject.toml`. Committed on `feat/full-revision` (`53f0d07`).

---

## Phase 0: Make the repository runnable

### 0.1 Fix `.gitignore` patterns that hid source folders ✅ done

The Python template patterns `lib/` and `models/` matched folders anywhere in the
tree, not just at the root:

| Pattern   | Folder it hid                                                   |
| --------- | --------------------------------------------------------------- |
| `models/` | `apps/backend/models/` (SQLAlchemy ORM models)                  |
| `lib/`    | `apps/frontend/app/lib/` (`api.ts`, `auth.tsx`, `types.ts`)     |

**Fix applied:** the patterns are now anchored to the repo root (`/lib/`,
`/lib64/`, `/models/`).

### 0.2 Restore or rebuild the missing folders ✅ done (rebuilt)

- [x] [`apps/backend/models/schemas.py`](../apps/backend/models/schemas.py) and
      [`__init__.py`](../apps/backend/models/__init__.py), which define `User`,
      `Document`, `DocumentChunk`, `Conversation` and `Message`. Every backend
      route imports them.
- [x] [`apps/frontend/app/lib/`](../apps/frontend/app/lib/): `api.ts`, `auth.tsx`
      and `types.ts`. Every page imports them.

Neither folder existed in git history or in the checkout, so both were rebuilt
from how the rest of the code uses them. If an original copy turns up on another
machine, diff it against the rebuilt version before replacing anything.

What the rebuild was based on:

- Backend fields used: `Document.status`, `chunk_count`, `error_message`,
  `file_path`, `file_name`, `file_size`, `file_type`, `tags`;
  `Conversation.document_ids`, `message_count`, `messages`;
  `Message.citations`, `metadata_`; `User.preferences`, `is_active`, `is_superuser`.
- Frontend functions used: `listConversations`, `getConversation`,
  `listDocuments`, `uploadDocument`, `deleteDocument`, `sendChatMessage`,
  `generateQuiz`, `API_BASE_URL`, and the `useAuth` / `AuthProvider` pair.

Notes on the rebuilt backend models:

- Tables: `users`, `documents`, `document_chunks`, `conversations`, `messages`.
- Lists and dicts (`tags`, `document_ids`, `citations`, `preferences`, message
  metadata) use the generic `JSON` type, so the schema also builds on SQLite for
  tests.
- `created_at` / `updated_at` are set by the database (`server_default=now()`).
  `updated_at` refreshes on every update, which keeps the sidebar's "recent chats"
  order correct.
- Deleting a user, document or conversation also deletes its chunks or messages,
  through `ON DELETE CASCADE` on the foreign keys and ORM `delete-orphan`
  cascades.
- `Conversation.messages` uses `lazy="selectin"`, ordered by
  `(created_at, id)`. The `id` tiebreak matters because PostgreSQL's `now()`
  gives the user and assistant messages saved in one transaction the same
  timestamp. This also fixes 1.10.
- The message column is named `metadata`, but the attribute is `metadata_`
  because SQLAlchemy reserves `metadata` on declarative classes.
- No migrations yet: tables are created by `init_db()` → `create_all`. See 2.4.

Notes on the rebuilt frontend:

- The API base URL comes from `NEXT_PUBLIC_API_BASE_URL` (default
  `http://localhost:8000/api/v1`).
- The JWT is stored in `localStorage` under `ai-tutor:token` and checked with
  `/auth/me` on load. Any 401 response on an authenticated request logs the user
  out.
- FastAPI error `detail` values, including validation error lists, are turned into
  readable messages.
- Signup falls back to the email's local part when the name is left blank,
  because the backend requires `full_name`.
- Uploads use the file name without its extension as the document title. Stored
  file names have their 32-character UUID prefix stripped for display.
- Chat uses the non-streaming `POST /chat/` endpoint for now. Switch to
  `/chat/stream` together with fix 1.5.
- `generateQuiz` accepts the page's `mode` but doesn't send it yet, because
  `QuizRequest` has no type field (see 1.15).

### 0.3 Add a smoke test ✅ done

- [x] [`tests/test_smoke.py`](../tests/test_smoke.py) contains:
  - `test_health_endpoint`: the app imports and `/health` returns 200. The
    lifespan isn't started, so PostgreSQL isn't needed.
  - `test_api_routes_are_registered`: key routes appear in the OpenAPI schema.
    It reads the schema rather than `app.routes`, because newer FastAPI versions
    nest included routers.
  - `test_orm_schema_creates_all_tables`: `create_all` on in-memory SQLite
    produces all five tables.
  - `test_protected_route_requires_token`: `/documents/` rejects anonymous
    requests.

Run with `python -m pytest`. No Docker services are needed.

### 0.4 Declare the `greenlet` dependency ✅ done

- [x] SQLAlchemy 2.1 no longer installs `greenlet` automatically, and
      `sqlalchemy.ext.asyncio` fails to import without it. A fresh install failed
      with `ImportError: ... requires that the Python 'greenlet' library is
      installed`. [`pyproject.toml`](../pyproject.toml) now requires
      `sqlalchemy[asyncio]`.

### 0.5 Verification

Done:

- [x] Backend: `pytest` passes 7 of 7 tests (3 existing + 4 smoke tests) on
      Python 3.12, SQLAlchemy 2.1.10, with the runtime dependencies installed.
- [x] ORM behaviour checked with a one-off script on SQLite (foreign keys on):
      default values, message ordering, the `metadata_` mapping, and cascading
      deletes from document to chunks and from conversation to messages.

Still to do:

- [ ] Frontend: run `npm install && npm run build` in `apps/frontend`. Node
      wasn't available when Phase 0 was done, so the rebuilt `lib` modules haven't
      been type-checked or built yet.
- [ ] End-to-end: start Docker services and the backend, then sign up, upload a
      document, wait for `completed` and ask a question in chat.
- [x] Commit Phase 0 on a branch (`feat/full-revision`, `53f0d07`).

---

## Phase 1: Bug fixes ✅ done

All 17 items are implemented. Before running the updated app, read
[Upgrading to Phase 1](#upgrading-to-phase-1) at the end of this section: the
embedding model changed and the frontend has new dependencies.

### Tutor behaviour (highest impact)

#### 1.1 The system prompt refuses general grammar questions ✅ done

- **File:** [`agents/tutor_graph.py`](../apps/backend/agents/tutor_graph.py)
- **Problem:** "Answer using only the provided context." When no document was
  selected, the prompt said "No relevant document context was found", so a
  question like "explain the subjunctive" got refused.
- **Fix applied:**
  - New `SYSTEM_PROMPT` for a language tutor: it uses its own knowledge, gives
    short examples, formats with Markdown, and gently corrects mistakes when the
    learner writes in the target language.
  - Document excerpts are optional. `CONTEXT_INSTRUCTIONS` (cite as [1], [2]…) are
    added only when excerpts were retrieved, and they go into the user turn, not
    the system prompt.
  - `build_system_prompt()` adds a learner profile from `User.preferences` when
    these keys are set: `target_language`, `native_language`, `cefr_level`,
    `explanation_language`. Nothing sets them yet; the Settings page for this
    comes in 3.1.
- **Behaviour change:** retrieval now runs **only when documents are selected**
  in chat. Before, an empty selection searched all of the user's documents on
  every message. That added an embedding call to each turn and mixed unrelated
  excerpts into general grammar questions. The chat page wording says so ("The
  tutor answers from its own knowledge").

#### 1.2 The chat has no memory ✅ done

- **Files:** [`services/llm.py`](../apps/backend/services/llm.py),
  [`agents/tutor_graph.py`](../apps/backend/agents/tutor_graph.py),
  [`api/routes/chat.py`](../apps/backend/api/routes/chat.py)
- **Problem:** only the current message was sent, so follow-ups such as "another
  example" lost the thread.
- **Fix applied:**
  - `LLMService` now calls Ollama `/api/chat` with a `messages` list
    (`chat()` and `stream_chat()` replace `generate()` and `stream_generate()`).
  - `history_from_messages()` takes the conversation's previous turns, keeps the
    last `CHAT_HISTORY_MESSAGES` (default 8), drops the oldest until they fit in
    `CHAT_HISTORY_CHAR_BUDGET` (default 2400 characters, sized for
    `OLLAMA_NUM_CTX=2048`), and never starts on an assistant turn.
  - `build_messages()` assembles system prompt → history → current turn.
  - Each request saves the conversation's `document_ids`, so reopening a thread
    restores the last selection.

#### 1.3 Qwen3 thinking output leaks into answers or empties them ✅ done

- **Files:** [`services/llm.py`](../apps/backend/services/llm.py),
  [`core/config.py`](../apps/backend/core/config.py)
- **Problem:** Qwen3's `<think>…</think>` block reached users in the streaming
  path, and could use the whole `num_predict` budget so non-streaming answers came
  back empty.
- **Fix applied:**
  - Requests send `"think": false` (setting `OLLAMA_DISABLE_THINKING`, default
    `true`).
  - Models created without thinking support (such as the current custom
    Modelfile) answer `400` to that option. The client then retries once without
    it and stops sending it for the rest of the process.
  - `ThinkTagFilter` strips `<think>` blocks from streamed text, even when a tag
    is split across chunks, and drops the blank lines models emit after
    `</think>`. If a think block never closes, its text is dropped.
  - `clean_model_response()` also removes an unclosed block.
  - Switching to the official `qwen3:1.7b` model is still planned in 2.3; with it,
    `think: false` is honoured directly.

#### 1.4 Ollama or Qdrant outages return HTTP 500 ✅ done

- **Files:** [`services/retrieval.py`](../apps/backend/services/retrieval.py),
  [`agents/tutor_graph.py`](../apps/backend/agents/tutor_graph.py)
- **Problem:** the fallback only covered generation; embedding and vector search
  ran first, unprotected.
- **Fix applied:**
  - `retrieve()` returns `[]` when there are no completed documents in scope,
    without calling the embedding model.
  - Embedding and search errors (`httpx.HTTPError`, Qdrant `ApiException`,
    dimension mismatches) are logged, and the tutor answers without excerpts.
  - Generation failures return a fallback that says what to check (Ollama
    running, `OLLAMA_MODEL` installed) plus up to 3 excerpts. The error is stored
    in the assistant message's `metadata.error`.
  - Weak matches are dropped with `RETRIEVAL_SCORE_THRESHOLD` (default 0.35).
    `RETRIEVAL_TOP_K` (default 5) sets how many excerpts are used.

#### 1.5 Streaming failures save partial or wrong messages ✅ done

- **File:** [`api/routes/chat.py`](../apps/backend/api/routes/chat.py)
- **Problem:** partial tokens and the fallback were glued together, and errors
  other than `httpx.HTTPError` skipped saving the reply.
- **Fix applied:**
  - Any exception during streaming is caught. Text already sent is kept, and a
    note is added ("The answer was cut off…"); if nothing was sent, the fallback
    answer is used instead.
  - An `event: error` SSE frame reports the error.
  - The reply is always saved in a `finally` block, shielded with
    `anyio.CancelScope(shield=True)`, so it is stored even if the browser
    disconnects mid-stream.
  - The stream ends with
    `data: {"done": true, "conversation_id", "message_id", "citations"}`, then
    `data: [DONE]`.
  - The frontend still uses the non-streaming `POST /chat/`. Switching the chat
    page to `/chat/stream` is a follow-up (see "Still open" below).

### Ingestion and retrieval

#### 1.6 PDF parsing blocks the server ✅ done

- **File:** [`services/ingestion.py`](../apps/backend/services/ingestion.py)
- **Fix applied:** `parser.parse` and `chunker.chunk_document` run in
  `asyncio.to_thread`, so the API stays responsive while a large PDF is
  processed.

#### 1.7 Documents stay "processing" after a restart ✅ done

- **Files:** [`services/ingestion.py`](../apps/backend/services/ingestion.py),
  [`main.py`](../apps/backend/main.py),
  [`api/routes/documents.py`](../apps/backend/api/routes/documents.py)
- **Fix applied:**
  - On startup, `ingestion_service.recover_interrupted()` marks `pending` and
    `processing` documents as `failed` with "Processing was interrupted by a
    server restart. Use Retry to process it again."
  - New endpoint `POST /api/v1/documents/{id}/reprocess` re-queues a document.
    It returns `409` if the document is already being processed, `410` if the
    file is gone from disk, and `404` if it isn't found.
  - The Documents page shows the error message on failed documents, with a
    **Retry** button.

#### 1.8 Text files fail on non-UTF-8 encodings ✅ done

- **File:** [`services/parser.py`](../apps/backend/services/parser.py)
- **Fix applied:** `decode_text()` handles UTF-16 (by BOM), then `utf-8-sig`, then
  `cp1252`, then UTF-8 with replacement characters. The detected encoding is
  stored in the parsed metadata.

#### 1.9 The chunker ignores non-Latin sentence punctuation ✅ done

- **File:** [`services/chunker.py`](../apps/backend/services/chunker.py)
- **Fix applied:**
  - `_find_break()` picks the **latest** sentence end in the second half of the
    window. Before, it picked the first punctuation type in a fixed list. Sentence
    ends now include `…`, `。`, `！`, `？`, `؟` and `।`.
  - If there is no sentence end, it falls back to a paragraph break, then a line
    break, then a space, so words aren't cut in half.

#### 1.10 Loading a conversation may raise `MissingGreenlet` ✅ done

- **File:** [`models/schemas.py`](../apps/backend/models/schemas.py)
- **Fix applied:** the rebuilt `Conversation.messages` relationship uses
  `lazy="selectin"` (see 0.2). `tests/test_chat_api.py` now exercises this on an
  async database.

#### 1.11 The embedding model is a poor fit for multilingual material ✅ done

- **Files:** [`services/embedding.py`](../apps/backend/services/embedding.py),
  [`services/qdrant_client.py`](../apps/backend/services/qdrant_client.py),
  [`core/config.py`](../apps/backend/core/config.py)
- **Fix applied:**
  - The default `OLLAMA_EMBED_MODEL` is now `bge-m3` (multilingual), with the new
    `EMBED_VECTOR_SIZE` setting (default 1024).
  - The Qdrant collection is created with `EMBED_VECTOR_SIZE`. If an existing
    collection has a different size, a clear error explains how to fix it.
  - Each embedding response is checked against `EMBED_VECTOR_SIZE`.
  - When the model is `nomic-embed-text`, the `search_query:` /
    `search_document:` prefixes are added automatically.
  - `embed_batch` reuses one HTTP client per batch run.

#### 1.12 Uploads are read fully into memory before the size check ✅ done

- **File:** [`api/routes/documents.py`](../apps/backend/api/routes/documents.py)
- **Fix applied:**
  - `_store_upload()` streams the upload to disk in 1 MB chunks. It stops with
    `413` once `MAX_UPLOAD_SIZE_MB` is exceeded, returns `400` for empty files, and
    deletes partial files on any error.
  - The default limit is lowered from 100 to 25 MB.

### Frontend

#### 1.13 Answers render as plain text ✅ done

- **Files:** [`components/Markdown.tsx`](../apps/frontend/app/components/Markdown.tsx),
  [`chat/page.tsx`](../apps/frontend/app/app/chat/page.tsx),
  [`globals.css`](../apps/frontend/app/globals.css),
  [`package.json`](../apps/frontend/package.json)
- **Fix applied:**
  - Assistant messages render through `react-markdown` + `remark-gfm` (new
    dependencies). User messages stay plain text.
  - New `.markdown` styles cover tables (scroll horizontally on narrow screens),
    lists, code, quotes and headings. Links open in a new tab.

#### 1.14 Several controls have no logic behind them ✅ done

- **Files:** [`chat/page.tsx`](../apps/frontend/app/app/chat/page.tsx),
  [`quizzes/page.tsx`](../apps/frontend/app/app/quizzes/page.tsx)
- **Fix applied:**
  - The "Tutor" mode dropdown and the "Add web URL" menu item are removed until
    they work (planned in 3.4 and as URL ingestion). The composer grid now has
    three columns.
  - Quiz options are selectable. When a question has `correct_index`, the right
    answer turns green, a wrong pick turns red, the question locks, and the
    explanation appears.
- Chat page wording now fits the language tutor (welcome message, heading,
  placeholder, "Thinking…" vs "Reading selected sources…").

#### 1.15 The quiz mode name doesn't match the backend ✅ done

- **Files:** [`api/schemas.py`](../apps/backend/api/schemas.py),
  [`lib/types.ts`](../apps/frontend/app/lib/types.ts),
  [`lib/api.ts`](../apps/frontend/app/lib/api.ts),
  [`quizzes/page.tsx`](../apps/frontend/app/app/quizzes/page.tsx)
- **Fix applied:**
  - `QuizRequest` has an optional `question_type` (`open_ended` /
    `multiple_choice`).
  - The frontend's `QuizMode` uses the same values and `generateQuiz` sends them.
  - Quiz generation itself is still a stub; it is replaced by the exercise
    generator in 3.3.

#### 1.16 The Documents page doesn't refresh itself ✅ done

- **Files:** [`lib/hooks.ts`](../apps/frontend/app/lib/hooks.ts),
  [`documents/page.tsx`](../apps/frontend/app/app/documents/page.tsx),
  [`chat/page.tsx`](../apps/frontend/app/app/chat/page.tsx)
- **Fix applied:**
  - `usePollWhileProcessing()` refreshes the document list every 4 s while any
    document is `pending` or `processing`, and stops when none are.
  - Used on the Documents page (silent refresh, no spinner) and in the chat
    source picker.

### Configuration

#### 1.17 Insecure defaults and noisy logs ✅ done

- **Files:** [`core/config.py`](../apps/backend/core/config.py),
  [`core/database.py`](../apps/backend/core/database.py)
- **Fix applied:**
  - New `SQL_ECHO` setting (default `false`) controls SQLAlchemy query logging,
    separate from `DEBUG`.
  - When `ENVIRONMENT` is anything other than `development` / `dev` / `local` /
    `test`, startup fails if `JWT_SECRET_KEY` or `SECRET_KEY` still has its
    `your-…` placeholder. The error shows how to generate a secret.

### New settings

All are optional and documented in [`.env.example`](../.env.example).

| Setting                     | Default   | Purpose                                              |
| --------------------------- | --------- | ---------------------------------------------------- |
| `SQL_ECHO`                  | `false`   | Log every SQL statement (1.17)                       |
| `OLLAMA_EMBED_MODEL`        | `bge-m3`  | Changed from `nomic-embed-text` (1.11)               |
| `OLLAMA_DISABLE_THINKING`   | `true`    | Send `"think": false` to the model (1.3)             |
| `EMBED_VECTOR_SIZE`         | `1024`    | Must match the embedding model (1.11)                |
| `CHAT_HISTORY_MESSAGES`     | `8`       | Previous turns sent to the model (1.2)               |
| `CHAT_HISTORY_CHAR_BUDGET`  | `2400`    | Character cap for that history (1.2)                 |
| `RETRIEVAL_TOP_K`           | `5`       | Excerpts per question (1.4)                          |
| `RETRIEVAL_SCORE_THRESHOLD` | `0.35`    | Drop weakly related excerpts (1.4)                   |
| `MAX_UPLOAD_SIZE_MB`        | `25`      | Lowered from 100 (1.12)                              |

### Tests added

40 tests in total (7 before Phase 1), all passing. Run with `python -m pytest`;
no Docker services are needed.

| File                                                            | Covers                                                                                                   |
| --------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| [`tests/conftest.py`](../tests/conftest.py)                     | Shared `client` fixture: the app on in-memory SQLite (`aiosqlite`) with auth bypassed                    |
| [`tests/test_llm.py`](../tests/test_llm.py)                     | Think-tag filtering, the `think` retry for `chat` and `stream_chat`, error propagation                   |
| [`tests/test_tutor_prompt.py`](../tests/test_tutor_prompt.py)   | System prompt, learner profile, excerpt formatting, history budgets, skipped retrieval, Ollama-down fallback |
| [`tests/test_chat_api.py`](../tests/test_chat_api.py)           | History sent on the second turn, message persistence and order, fallback, streaming cut-off and error event |
| [`tests/test_documents_api.py`](../tests/test_documents_api.py) | Startup recovery, the reprocess endpoint (200 / 404 / 409 / 410)                                         |
| [`tests/test_ingestion_utils.py`](../tests/test_ingestion_utils.py) | CJK chunking, encodings, upload size limits, retrieval resilience, secret validation, `SQL_ECHO`     |

`aiosqlite` is added to the `dev` extras in `pyproject.toml`.

### Upgrading to Phase 1

1. **Pull the new embedding model:**
   `docker exec -it aitutor-ollama ollama pull bge-m3`
2. **Reset vectors if you ingested documents before:** the old collection holds
   768-dim vectors. Either set `QDRANT_COLLECTION_NAME=documents_bge_m3` in
   `.env`, or delete the `documents` collection
   (`curl -X DELETE http://localhost:6333/collections/documents`). Then press
   **Retry** on each document, or call `/reprocess`. To keep `nomic-embed-text`
   instead, set `OLLAMA_EMBED_MODEL=nomic-embed-text` and `EMBED_VECTOR_SIZE=768`.
3. **Install the new frontend dependencies:** `npm install` in `apps/frontend`.
   This also updates `package-lock.json`, which wasn't regenerated because Node
   wasn't available.
4. **Reinstall the backend dev extras** for the tests: `pip install -e ".[dev]"`.

### Still open after Phase 1

- [ ] Frontend type-check and build (`npm run build`). Not yet run, because Node
      isn't available on the machine Phase 0 and 1 were developed on.
- [ ] Switch the chat page to `/chat/stream` so replies appear as they are
      generated. The backend side is ready (1.5).
- [ ] Manual end-to-end check with Ollama running: general grammar question
      without documents, a follow-up that relies on history, a question with a
      selected document, and a reply that uses a Markdown table.
- [ ] Commit Phase 1.

---

## Phase 2: Make it easier to install and run

### 2.1 Trim Python dependencies

- **File:** [`pyproject.toml`](../pyproject.toml)
- These are listed but never imported: `sentence-transformers` (pulls in
  PyTorch, several GB), `docling`, `unstructured`, `langchain`,
  `langchain-community`, `litellm`, `pandas`, `numpy`, `pytesseract`, `Pillow`,
  `pypdf`, `pymupdf4llm`, `beautifulsoup4`, `rank-bm25`, `redis`,
  `psycopg2-binary`, `aiohttp`, `requests`, `tenacity`, `tqdm`.
- Keep roughly: `fastapi`, `uvicorn[standard]`, `pydantic`, `pydantic-settings`,
  `email-validator`, `sqlalchemy`, `asyncpg`, `alembic`,
  `python-jose[cryptography]`, `passlib[bcrypt]`, `bcrypt`, `python-multipart`,
  `httpx`, `qdrant-client`, `langgraph`, `PyMuPDF`, `python-docx`, `loguru`,
  `python-dotenv`.
- `[tool.mypy] strict = true` doesn't match the current code. Relax it or fix
  the types gradually.

### 2.2 Simplify Docker Compose

- **File:** [`infra/docker-compose.yml`](../infra/docker-compose.yml)
- [ ] Remove `redis` and `searxng` (unused). Add them back when a feature needs them.
- [ ] Move Langfuse off port 3000, which clashes with Next.js. Its `langfuse`
      database is also never created.
- [ ] Pin image versions instead of `:latest` (Qdrant, Ollama).
- [ ] Use `${POSTGRES_USER}` in the Postgres health check instead of a
      hard-coded `postgres`.

### 2.3 Use the official model and consider a bigger one

- Replace the custom GGUF + Modelfile step with `ollama pull qwen3:1.7b`. The
  official chat template handles thinking mode correctly (see 1.3).
- 1.7B models are weak at explaining grammar outside English. On a 16 GB laptop,
  `qwen3:4b` or `gemma3:4b` (about 3 GB at Q4) give noticeably better
  explanations and exercises. Make the model selectable in Settings.

### 2.4 Add Alembic migrations

- `Base.metadata.create_all` creates missing tables but never changes existing
  ones. Set up Alembic before adding the Phase 3 tables.

### 2.5 One-command start (optional)

- Add a `make dev` / `scripts/dev.ps1` that starts infrastructure, pulls models
  if they're missing, and runs the backend and frontend.
- Longer term, for a single-user laptop app: consider SQLite + `sqlite-vec`
  instead of Postgres + Qdrant to remove Docker entirely.

### 2.6 Small cleanups

- The README says "Lumira" but the UI and API say "AI Tutor". Pick one name.
- `get_current_user` and `get_current_active_user` both check `is_active`.
- `get_pagination_params` in `deps.py` is unused; routes repeat the logic inline.
- Found during Phase 0 testing:
  - PyMuPDF warns that the `fitz` import name is deprecated. Change
    `import fitz` to `import pymupdf` in
    [`services/parser.py`](../apps/backend/services/parser.py).
  - pytest-asyncio warns that `asyncio_default_fixture_loop_scope` is unset. Add
    `asyncio_default_fixture_loop_scope = "function"` under
    `[tool.pytest.ini_options]`.

---

## Phase 3: Language-learning features

### 3.1 Learner profile

Store in `User.preferences` and edit on the Settings page:

```json
{
  "target_language": "es",
  "native_language": "en",
  "cefr_level": "B1",
  "explanation_language": "native",
  "accent_strict": false
}
```

Add it to every system prompt: *"The learner is a B1 Spanish learner whose native
language is English. Explain in English, give examples in Spanish."*

### 3.2 Vocabulary deck with spaced repetition

New tables:

- `VocabItem`: `user_id`, `language`, `term`, `translation`, `part_of_speech`,
  `gender`, `example`, `notes`, `tags`, `source_document_id`, `created_at`
- `ReviewState`: `vocab_item_id`, `due_at`, `stability`, `difficulty`, `reps`,
  `lapses`, `last_review_at` (use the `fsrs` Python package for scheduling)
- `ReviewLog`: `vocab_item_id`, `rating` (again/hard/good/easy), `reviewed_at`

Endpoints:

- `GET/POST/PATCH/DELETE /vocab`
- `GET /vocab/due`, which returns today's review queue
- `POST /vocab/{id}/review` with `{rating}`
- `POST /vocab/extract` with `{document_id | text}`. The LLM proposes vocabulary
  items, and the user approves them before they enter the deck.

### 3.3 Exercise generator

`POST /exercises/generate` with `{type, topic | grammar_point, document_ids?, count, level}`.

Exercise types:

| Type                | Example                                         | Grading                  |
| ------------------- | ----------------------------------------------- | ------------------------ |
| `cloze`             | "Ayer yo ___ (ir) al cine." → *fui*             | In code                  |
| `multiple_choice`   | Pick the correct article / tense                | In code                  |
| `conjugation`       | Conjugate *tener* in the preterite              | In code                  |
| `translation_to`    | Native → target                                 | LLM with rubric          |
| `translation_from`  | Target → native                                 | LLM with rubric          |
| `error_correction`  | Find and fix the mistake                        | In code + LLM feedback   |
| `reorder`           | Put the words in the right order                | In code                  |
| `matching`          | Match terms to translations                     | In code                  |

Implementation notes:

- Use **Ollama structured outputs**: pass `format=ExerciseSet.model_json_schema()`
  so even a small model returns valid JSON. Validate with Pydantic and retry once
  on failure.
- Code grading normalises case and whitespace. When `accent_strict` is off,
  missing accents are accepted but pointed out.
- Store `ExerciseAttempt` rows (`exercise`, `answer`, `correct`, `grammar_point`)
  so weak areas can be tracked and suggested later.
- Vocabulary drills can draw from the user's own `VocabItem`s.

### 3.4 Chat modes

Connect the existing mode dropdown:

- **Explain:** grammar explanations with examples at the learner's level
  (default).
- **Conversation practice:** chat in the target language. The tutor replies
  naturally, then lists corrections of the learner's mistakes.
- **Ask my documents:** today's grounded document chat with citations.

### 3.5 Reuse the existing pages

| Current page | Becomes                                                      |
| ------------ | ------------------------------------------------------------ |
| Flashcards   | Vocabulary deck + daily review session                       |
| Quizzes      | Exercise generator with instant grading                      |
| Chat         | Modes from 3.4                                               |
| Documents    | Unchanged, plus an "Extract vocabulary" action               |
| Mindmaps     | Hide for now; maybe grammar-topic maps later                 |
| Settings     | Learner profile + model selection                            |

### 3.6 Later ideas

- Progress dashboard: due reviews, streak, accuracy per grammar point.
- Text-to-speech for vocabulary and examples (Piper runs locally).
- Anki import/export (`.apkg` or CSV).
- Built-in CEFR grammar topic lists per language for guided revision.

---

## Phase 4: Testing

- [x] Smoke tests: the app imports, `/health` returns 200, routes are
      registered, the ORM schema builds (see 0.3).
- [x] Unit tests: chunker (including CJK punctuation), parser encodings (Phase 1).
- [ ] Unit tests: answer normalisation and accent handling, FSRS scheduling
      (with Phase 3).
- [x] API tests with a mocked Ollama: chat history, fallback when Ollama or
      Qdrant is down, streaming errors, document reprocessing (Phase 1).
- [ ] API tests: exercise JSON validation and retry (with 3.3).
- [ ] Frontend: `npm run build` and `next lint` in CI.

---

## Suggested order

1. ~~**Phase 0:** restore the models and `lib` files.~~ ✅ Done. Finish the
   frontend build check and commit (see 0.5).
2. ~~**Phase 1, items 1.1–1.4:** prompt, memory, thinking leak, outage handling.~~
   ✅ Done, along with the rest of Phase 1. Open: frontend build, streaming chat
   UI, manual check (see "Still open after Phase 1").
3. **Phase 2.1–2.3:** trim dependencies, simplify Docker, switch the model.
   **← next**
4. **Phase 2.4:** Alembic, before any new tables.
5. **Phase 3.1 + 3.3:** learner profile and exercise generator.
6. **Phase 3.2:** vocabulary deck with spaced repetition.
7. Phase 3.4–3.5 alongside the above.
