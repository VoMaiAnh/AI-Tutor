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
| 1. Bug fixes                            | 🟡 1 of 17 done (1.10, fixed by the rebuilt models)         |
| 2. Easier install and run               | ⬜ Not started                                              |
| 3. Language-learning features           | ⬜ Not started                                              |
| 4. Testing                              | 🟡 Smoke tests added                                        |

### Changelog

- **2026-12-05, Phase 0:** fixed `.gitignore`; rebuilt the backend ORM models and
  the frontend `lib` modules; added smoke tests; required `sqlalchemy[asyncio]`
  in `pyproject.toml`. Not yet committed.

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
- [ ] Commit Phase 0 on a branch.

---

## Phase 1: Bug fixes

### Tutor behaviour (highest impact)

#### 1.1 The system prompt refuses general grammar questions

- **File:** [`apps/backend/agents/tutor_graph.py:13`](../apps/backend/agents/tutor_graph.py#L13)
- **Problem:** "Answer using only the provided context." When no document is
  selected, the prompt says "No relevant document context was found", so a
  question like "explain the subjunctive" gets refused.
- **Fix:** let the model use its own language knowledge. Treat retrieved documents
  as optional extra context, and cite them only when they are used. Inject the
  learner profile (see 3.1) into the system prompt.

#### 1.2 The chat has no memory

- **Files:** [`tutor_graph.py:29`](../apps/backend/agents/tutor_graph.py#L29),
  [`services/llm.py`](../apps/backend/services/llm.py)
- **Problem:** `build_prompt` sends only the current message, so follow-ups such
  as "another example" or "make it harder" lose the thread.
- **Fix:** switch from Ollama `/api/generate` to `/api/chat`. Send the last N
  messages of the conversation (N≈6–10, trimmed to fit `OLLAMA_NUM_CTX`) as
  `messages=[{"role": ..., "content": ...}]`.

#### 1.3 Qwen3 thinking output leaks into answers or empties them

- **Files:** [`api/routes/chat.py:258`](../apps/backend/api/routes/chat.py#L258),
  [`services/llm.py:74`](../apps/backend/services/llm.py#L74),
  [`infra/ollama/Modelfile`](../infra/ollama/Modelfile)
- **Problem:** Qwen3 writes a `<think>…</think>` block before its answer. The
  streaming path never strips it, so users see it. In the non-streaming path the
  block can use the whole `num_predict=384` budget, so the cleaned answer comes
  back empty.
- **Fix:** use the official `qwen3:1.7b` model (see 2.3) and send
  `"think": false` in the request. Fallback: add `/no_think` to the prompt. Keep
  `clean_model_response` as a safety net and apply the same filtering to streamed
  tokens.

#### 1.4 Ollama or Qdrant outages return HTTP 500

- **Files:** [`services/retrieval.py:29`](../apps/backend/services/retrieval.py#L29),
  [`tutor_graph.py:67`](../apps/backend/agents/tutor_graph.py#L67),
  [`chat.py:175`](../apps/backend/api/routes/chat.py#L175)
- **Problem:** the fallback only covers generation. Embedding and vector search
  run first and aren't protected. They also run even when the user has no
  completed documents.
- **Fix:** skip retrieval when there are no completed documents. Wrap retrieval in
  `try/except (httpx.HTTPError, qdrant exceptions)`, log the error and continue
  without context.

#### 1.5 Streaming failures save partial or wrong messages

- **File:** [`chat.py:255`](../apps/backend/api/routes/chat.py#L255)
- **Problem:** if Ollama fails mid-stream, the partial tokens and the fallback
  text are joined together. Errors other than `httpx.HTTPError` (for example a
  JSON decode error) skip saving the assistant message, which leaves
  `message_count` wrong.
- **Fix:** catch `Exception`, keep the partial answer plus an error note, and
  always save the message in a `finally` block. Send an
  `event: error` SSE frame so the UI can show it.

### Ingestion and retrieval

#### 1.6 PDF parsing blocks the server

- **File:** [`services/ingestion.py:51`](../apps/backend/services/ingestion.py#L51)
- **Problem:** `parser.parse` (PyMuPDF) is synchronous and runs on the event loop,
  so the whole API freezes while a large PDF is parsed.
- **Fix:** `parsed_doc = await asyncio.to_thread(parser.parse, file_path)`.

#### 1.7 Documents stay "processing" after a restart

- **Files:** [`main.py`](../apps/backend/main.py),
  [`api/routes/documents.py:103`](../apps/backend/api/routes/documents.py#L103)
- **Problem:** `BackgroundTasks` is lost when the server restarts, and nothing
  resets the status.
- **Fix:** on startup, mark `pending`/`processing` documents as `failed` with
  "Interrupted, please retry", or re-queue them. Add a
  `POST /documents/{id}/reprocess` endpoint.

#### 1.8 Text files fail on non-UTF-8 encodings

- **File:** [`services/parser.py:93`](../apps/backend/services/parser.py#L93)
- **Problem:** strict UTF-8. Notes saved on Windows are often cp1252 / Latin-1,
  which is common for Spanish, French and German material.
- **Fix:** try `utf-8-sig`, then `cp1252`, then decode with `errors="replace"`.

#### 1.9 The chunker ignores non-Latin sentence punctuation

- **File:** [`services/chunker.py:47`](../apps/backend/services/chunker.py#L47)
- **Problem:** boundaries are only `. ! ?` and blank lines, so Chinese and
  Japanese text is cut at arbitrary points.
- **Fix:** add `。`, `！`, `？`, `؟`, `।` and a single `\n` fallback.

#### 1.10 Loading a conversation may raise `MissingGreenlet` ✅ done

- **File:** [`chat.py:103`](../apps/backend/api/routes/chat.py#L103)
- **Problem:** `conversation.messages` is loaded lazily inside an async session.
  This fails unless the relationship is configured with `lazy="selectin"`.
- **Fix applied:** the rebuilt `Conversation.messages` relationship uses
  `lazy="selectin"` (see 0.2).

#### 1.11 The embedding model is a poor fit for multilingual material

- **Files:** [`services/embedding.py`](../apps/backend/services/embedding.py),
  [`services/qdrant_client.py:45`](../apps/backend/services/qdrant_client.py#L45)
- **Problem:** `nomic-embed-text` is mostly English. It also expects
  `search_query:` / `search_document:` prefixes, which aren't sent. The vector
  size is hard-coded to 768.
- **Fix:** switch to `bge-m3` (multilingual, 1024 dimensions) and add an
  `EMBED_VECTOR_SIZE` setting. On startup, check that the collection's vector size
  matches the setting and fail with a clear message if it doesn't. Changing models
  means re-ingesting documents.

#### 1.12 Uploads are read fully into memory before the size check

- **File:** [`documents.py:67`](../apps/backend/api/routes/documents.py#L67)
- **Fix:** stream to disk in chunks and stop once `MAX_UPLOAD_SIZE_MB` is
  exceeded. Lower the default to around 25 MB.

### Frontend

#### 1.13 Answers render as plain text

- **File:** [`app/app/chat/page.tsx:275`](../apps/frontend/app/app/chat/page.tsx#L275)
- **Fix:** render with `react-markdown` + `remark-gfm` so tables (conjugations,
  declensions) and lists display properly.

#### 1.14 Several controls have no logic behind them

- Quiz option buttons do nothing ([`quizzes/page.tsx:107`](../apps/frontend/app/app/quizzes/page.tsx#L107)).
- The "Tutor" mode dropdown does nothing ([`chat/page.tsx:342`](../apps/frontend/app/app/chat/page.tsx#L342)).
- "Add web URL" only shows a status message.
- **Fix:** connect them as part of Phase 3, or hide them until they work.

#### 1.15 The quiz mode name doesn't match the backend

- **Files:** [`quizzes/page.tsx:13`](../apps/frontend/app/app/quizzes/page.tsx#L13),
  [`api/schemas.py:233`](../apps/backend/api/schemas.py#L233)
- **Problem:** the frontend sends `"qa"` and the backend expects `"open_ended"`.
- **Fix:** replace both with the exercise types from 3.3.

#### 1.16 The Documents page doesn't refresh itself

- **File:** [`documents/page.tsx`](../apps/frontend/app/app/documents/page.tsx)
- **Fix:** poll `GET /documents/{id}/status` every 3–5 s while any document is
  `pending` or `processing`.

### Configuration

#### 1.17 Insecure defaults and noisy logs

- **File:** [`core/config.py`](../apps/backend/core/config.py)
- `DEBUG=True` by default turns on SQLAlchemy `echo`, which logs every query.
  Separate `SQL_ECHO` from `DEBUG` and default it to `False`.
- Refuse to start if `ENVIRONMENT != "development"` and `JWT_SECRET_KEY` still has
  its placeholder value.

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
- [ ] Unit tests: chunker (including CJK punctuation), parser encodings, answer
      normalisation and accent handling, FSRS scheduling.
- [ ] API tests with a mocked Ollama: chat fallback when Ollama or Qdrant is down,
      exercise JSON validation and retry.
- [ ] Frontend: `npm run build` and `next lint` in CI.

---

## Suggested order

1. ~~**Phase 0:** restore the models and `lib` files.~~ ✅ Done. Finish the
   frontend build check and commit (see 0.5).
2. **Phase 1, items 1.1–1.4:** prompt, memory, thinking leak, outage handling.
   **← next**
3. **Phase 2.1–2.3:** trim dependencies, simplify Docker, switch the model.
4. **Phase 2.4:** Alembic, before any new tables.
5. **Phase 3.1 + 3.3:** learner profile and exercise generator.
6. **Phase 3.2:** vocabulary deck with spaced repetition.
7. The remaining Phase 1 items, plus 3.4–3.5, alongside the above.
