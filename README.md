# Lumira - Personal AI Tutor

Lumira is a local-first personal AI tutor that lets users upload study material,
ask document-grounded questions, and review answers with citations. The project
combines a FastAPI backend, a Next.js multiuser frontend, PostgreSQL, Qdrant,
and local Ollama models so the MVP can run on a personal laptop.

## Main Features

- Multiuser authentication with JWT login and signup.
- Public landing, documentation, login, signup, and forgot-password pages.
- Protected study workspace with chat, documents, quizzes, flashcards,
  mindmaps, and settings pages.
- Document upload and background ingestion for PDF, DOCX, TXT, and Markdown.
- Chunking, embedding, and per-user vector search with Qdrant.
- Document-grounded chat with retrieved citations and source excerpts.
- Real conversation history in the app sidebar.
- Local Ollama inference using a lightweight Qwen3 1.7B GGUF model.
- Multilingual Ollama embeddings through `bge-m3`.
- Frontend shells for future flashcard and mindmap generation endpoints.

## Project Structure

```text
.
├── apps/
│   ├── backend/
│   │   ├── agents/              # LangGraph tutor orchestration
│   │   ├── api/                 # FastAPI routes, dependencies, schemas
│   │   ├── core/                # Config, database, security
│   │   ├── models/              # SQLAlchemy ORM models
│   │   └── services/            # Parsing, chunking, embedding, retrieval, LLM, Qdrant
│   └── frontend/
│       ├── app/                 # Next.js App Router pages/components
│       ├── package.json
│       └── tsconfig.json
├── infra/
│   ├── docker-compose.yml       # PostgreSQL, Redis, Qdrant, Ollama, SearXNG
│   ├── ollama/                  # Ollama Modelfile and local GGUF mount point
│   └── searxng/                 # SearXNG local config
├── research/                    # Planning and research notes
├── tests/                       # Backend tests
├── uploads/                     # Local uploaded files, ignored by git
├── .env.example
├── pyproject.toml
└── README.md
```

`notebooks/` and `packages/` are not part of the current runtime schema. They
were placeholder scaffolds and can be removed if they are still present locally.
The active Python package target is `apps`.

## Technology Stack

### Backend

- Python 3.11+
- FastAPI
- SQLAlchemy async ORM
- PostgreSQL with `asyncpg`
- Redis
- Qdrant vector database
- LangGraph for tutor orchestration
- Pydantic and pydantic-settings
- PyMuPDF and python-docx for document parsing
- Loguru for logging

### Frontend

- Next.js 15 App Router
- React 19
- TypeScript
- Custom CSS
- `lucide-react` icons

### Local AI Models

- Tutor model: `qwen3-1.7b-instruct-q4km`
- Source format: Qwen3 1.7B Instruct GGUF `Q4_K_M`
- Runtime: Ollama
- Embedding model: `bge-m3` (multilingual, 1024 dimensions)

The model is intentionally small for CPU-only local use on a 16 GB RAM laptop.
Generation is capped through Ollama options to avoid long local timeouts.

## Backend API Surface

Current implemented endpoints include:

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `GET /api/v1/auth/me`
- `POST /api/v1/documents/upload`
- `GET /api/v1/documents/`
- `GET /api/v1/documents/{document_id}`
- `GET /api/v1/documents/{document_id}/status`
- `POST /api/v1/documents/{document_id}/reprocess`
- `DELETE /api/v1/documents/{document_id}`
- `POST /api/v1/chat/`
- `POST /api/v1/chat/stream`
- `GET /api/v1/chat/conversations`
- `GET /api/v1/chat/conversations/{conversation_id}`
- `DELETE /api/v1/chat/conversations/{conversation_id}`
- `POST /api/v1/quiz/generate`
- `POST /api/v1/quiz/evaluate`

Planned endpoints include URL source ingestion, flashcard generation, mindmap
generation, and real password reset email delivery.

## Local Setup

### 1. Create environment file

```powershell
Copy-Item .env.example .env
```

Review `.env` and keep these local defaults unless you need custom ports:

```text
API_V1_PREFIX=/api/v1
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen3-1.7b-instruct-q4km
OLLAMA_EMBED_MODEL=bge-m3
QDRANT_URL=http://localhost:6333
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/aitutor
```

### 2. Start infrastructure

Make sure Docker Desktop is running, then start the local services:

```powershell
docker compose -f infra/docker-compose.yml up -d postgres redis qdrant searxng ollama
```

### 3. Prepare Ollama models

Place the Qwen3 GGUF file here:

```text
infra/ollama/qwen3-1.7b-instruct-q4_k_m.gguf
```

Create the local tutor model:

```powershell
docker exec -it -w /models aitutor-ollama ollama create qwen3-1.7b-instruct-q4km -f Modelfile
```

Pull the embedding model:

```powershell
docker exec -it aitutor-ollama ollama pull bge-m3
```

Quick Ollama check:

```powershell
docker exec -it aitutor-ollama ollama list
```

### 4. Install backend dependencies

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

### 5. Run backend

```powershell
.\.venv\Scripts\python.exe -m uvicorn apps.backend.main:app --reload --host 0.0.0.0 --port 8000
```

Backend docs are available at:

```text
http://localhost:8000/docs
```

### 6. Run frontend

```powershell
cd apps/frontend
npm install
npm run dev
```

Open:

```text
http://localhost:3000
```

## Frontend Routes

Public routes:

- `/`
- `/docs`
- `/login`
- `/signup`
- `/forgot-password`

Protected routes:

- `/app/chat`
- `/app/documents`
- `/app/quizzes`
- `/app/flashcards`
- `/app/mindmaps`
- `/app/settings`

## Development Checks

Frontend build:

```powershell
cd apps/frontend
npm run build
```

Backend compile:

```powershell
.\.venv\Scripts\python.exe -m compileall apps\backend
```

Backend tests:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## Notes For Local Use

- Uploads are stored in `uploads/`, which is ignored by git.
- GGUF files are ignored by git because they are large local model artifacts.
- Failed document ingestion usually means the document status should be checked
  from the Documents page or `/api/v1/documents/{document_id}/status`.
- Ask questions only against documents with status `completed`.
- If Ollama responds slowly, keep `OLLAMA_NUM_PREDICT` and `OLLAMA_NUM_CTX`
  conservative for CPU-only usage.

## Roadmap

- URL source ingestion.
- Real forgot-password email flow.
- Conversation rename and richer chat management.
- Flashcard generation endpoint.
- Mindmap generation endpoint.
- More complete quiz generation and evaluation.
- Retrieval benchmarking against optional local vector alternatives.
