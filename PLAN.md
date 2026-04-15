# Cornell-CPNH AI Research Assistant - MVP Plan

## Context

Cornell-CPNH needs an AI research assistant that lets researchers ask natural language questions against a corpus of scientific literature. The system extracts data from PDFs/HTML (text, tables, figures) using methods proven by the SciDaSynth/SciDaEx project, indexes them in a RAG pipeline, and serves answers via a Slack bot. A simple back-office web app handles document management with user authentication.

We're building fresh (not porting SciDaEx), but reusing its proven patterns: chunking strategy, multi-vector retrieval, LLM-based table/figure extraction prompts.

**Key decisions:**
- LLM/Embeddings: OpenAI (GPT-4o + text-embedding-3-small)
- Vector DB: PostgreSQL + pgvector (single DB for metadata + vectors)
- Package manager: uv
- Back-office: FastAPI + React with user account auth
- Interface: Slack bot (Socket Mode)
- Extraction: Built from scratch, inspired by SciDaEx

---

## Project Structure

```
cpnh/
├── pyproject.toml
├── uv.lock
├── .env.example
├── .gitignore
├── README.md
├── Dockerfile
├── docker-compose.yml
│
├── backend/
│   └── cpnh_assistant/
│       ├── __init__.py
│       ├── __main__.py              # Entry point: starts FastAPI + Slack bot
│       ├── config.py                # pydantic-settings config from env vars
│       │
│       ├── extraction/              # PDF/HTML content extraction
│       │   ├── __init__.py
│       │   ├── pdf_extractor.py     # Text, table, figure extraction from PDFs
│       │   ├── html_extractor.py    # HTML source extraction
│       │   └── chunker.py           # Text chunking (SciDaEx-inspired)
│       │
│       ├── rag/                     # RAG pipeline
│       │   ├── __init__.py
│       │   ├── embeddings.py        # OpenAI embeddings wrapper
│       │   ├── vectorstore.py       # pgvector store + search
│       │   ├── retriever.py         # Custom retriever over pgvector
│       │   └── chain.py            # RAG chain (retrieval + generation)
│       │
│       ├── slack/                   # Slack bot
│       │   ├── __init__.py
│       │   ├── bot.py               # Slack Bolt app + Socket Mode
│       │   ├── handlers.py          # Event handlers (mention, DM, file upload)
│       │   └── formatters.py        # Format responses for Slack blocks
│       │
│       ├── api/                     # FastAPI back-office API
│       │   ├── __init__.py
│       │   ├── app.py               # FastAPI app factory
│       │   ├── auth.py              # Auth routes (login, register, JWT)
│       │   ├── documents.py         # Document CRUD routes
│       │   └── deps.py              # Dependencies (current_user, db session)
│       │
│       ├── models/                  # Database models
│       │   ├── __init__.py
│       │   ├── database.py          # PostgreSQL + SQLAlchemy async setup
│       │   ├── user.py              # User model
│       │   ├── document.py          # Document model
│       │   └── chunk.py             # Chunk model (with pgvector embedding column)
│       │
│       └── documents/               # Document lifecycle
│           ├── __init__.py
│           └── manager.py           # Ingest, index, delete orchestration
│
├── frontend/                        # React back-office UI
│   ├── package.json
│   ├── vite.config.ts
│   ├── tsconfig.json
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── api/
│       │   └── client.ts            # Axios instance with JWT interceptor
│       ├── pages/
│       │   ├── Login.tsx
│       │   ├── Documents.tsx        # List, upload, delete documents
│       │   └── DocumentDetail.tsx   # View extraction results, status
│       └── components/
│           ├── Layout.tsx
│           ├── UploadForm.tsx
│           └── DocumentTable.tsx
│
├── data/                            # Runtime data (gitignored)
│   └── pdfs/                        # Uploaded PDF files (DB handles everything else)
│
└── tests/
    ├── conftest.py
    ├── test_extraction/
    ├── test_rag/
    ├── test_api/
    └── test_slack/
```

---

## Component Details

### 1. Configuration (`config.py`)

Pydantic Settings loading from `.env`:

```
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o
OPENAI_EMBEDDING_MODEL=text-embedding-3-small

SLACK_BOT_TOKEN=xoxb-...
SLACK_APP_TOKEN=xapp-...

DATABASE_URL=postgresql+asyncpg://cpnh:cpnh@localhost:5432/cpnh
DATA_DIR=./data

JWT_SECRET=...
```

### 2. Extraction Pipeline (`extraction/`)

Inspired by SciDaEx's `preprocess.py` and `utils.py`:

- **`pdf_extractor.py`**: Uses `unstructured` library's `partition_pdf()` to extract text elements. LLM-based table extraction via OpenAI (prompts adapted from SciDaEx's `globalVariable.py`). Figure caption extraction from text patterns. Returns structured chunks with metadata (source doc, page, content type).

- **`html_extractor.py`**: Uses `beautifulsoup4` + `trafilatura` for clean text extraction from HTML scientific articles. Handles common publisher HTML formats.

- **`chunker.py`**: Text chunking with SciDaEx defaults: target 3800 chars, max 4000, min combine threshold 2000. Respects section boundaries. Excludes reference sections.

### 3. RAG Pipeline (`rag/`)

- **`embeddings.py`**: Thin wrapper around OpenAI `text-embedding-3-small`. Handles batching.

- **`vectorstore.py`**: Uses pgvector for vector storage and similarity search. Chunks are stored in a `chunks` table with an `embedding vector(1536)` column. Search uses pgvector's cosine distance operator (`<=>`). All vectors live in PostgreSQL alongside the metadata — no separate vector DB to manage.

- **`retriever.py`**: Custom LangChain retriever that queries pgvector. Follows SciDaEx's multi-vector pattern: embeds chunk summaries for retrieval, but returns the original full-text chunks as context. Supports filtering by document ID.

- **`chain.py`**: LangChain LCEL chain: retriever -> format context -> LLM prompt -> response. Conversational prompt template (not SciDaEx's JSON-structured output). Includes source citations in the response.

### 4. Slack Bot (`slack/`)

Uses `slack-bolt` in **Socket Mode** (no public URL needed):

- **`bot.py`**: Initializes Slack Bolt app, registers event listeners, starts Socket Mode handler in a background thread alongside FastAPI.

- **`handlers.py`**:
  - `app_mention` -> extract question -> run RAG chain -> reply in thread
  - `message.im` (DMs) -> same flow
  - Acknowledges immediately, shows typing indicator, posts answer

- **`formatters.py`**: Converts RAG output to Slack Block Kit format. Handles Slack's 3000-char block limit. Shows source documents as compact citations.

### 5. Back-Office API (`api/`)

FastAPI serving both the API and the React static build:

- **`auth.py`**:
  - `POST /api/auth/register` - Create account (username + password)
  - `POST /api/auth/login` - Returns JWT token
  - Passwords hashed with `bcrypt` via `passlib`
  - JWT tokens via `python-jose`

- **`documents.py`**:
  - `GET /api/documents` - List all documents with status
  - `POST /api/documents/upload` - Upload PDF/HTML file
  - `GET /api/documents/{id}` - Document details + extraction status
  - `DELETE /api/documents/{id}` - Remove document and its index
  - `POST /api/documents/{id}/reprocess` - Re-run extraction

- **`app.py`**: Mounts the React build as static files at `/`, API at `/api`. Serves both from a single process.

### 6. Database Models (`models/`)

SQLAlchemy 2.0 (async) with PostgreSQL + pgvector:

```sql
CREATE EXTENSION IF NOT EXISTS vector;

-- Users table
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now()
);

-- Documents table
CREATE TABLE documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    filename TEXT NOT NULL,
    content_type TEXT,            -- "pdf" or "html"
    status TEXT DEFAULT 'pending', -- pending | processing | ready | failed
    error_message TEXT,
    chunk_count INTEGER,
    uploaded_by UUID REFERENCES users(id),
    uploaded_at TIMESTAMPTZ DEFAULT now(),
    processed_at TIMESTAMPTZ
);

-- Chunks table (with pgvector embedding)
CREATE TABLE chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID REFERENCES documents(id) ON DELETE CASCADE,
    content TEXT NOT NULL,         -- Original full text
    summary TEXT,                  -- LLM-generated summary (used for embedding)
    chunk_type TEXT DEFAULT 'text', -- text | table | figure
    page_number INTEGER,
    embedding vector(1536),        -- OpenAI text-embedding-3-small dimension
    created_at TIMESTAMPTZ DEFAULT now()
);

-- HNSW index for fast similarity search
CREATE INDEX ON chunks USING hnsw (embedding vector_cosine_ops);
```

Using async SQLAlchemy (`asyncpg` driver) for non-blocking DB access. The `pgvector` Python package provides the `Vector` SQLAlchemy type. Alembic handles migrations.

### 7. Document Manager (`documents/manager.py`)

Orchestrates the full ingestion pipeline:
1. Save uploaded file to `data/pdfs/{doc_id}.pdf`
2. Update document status to `processing` in PostgreSQL
3. Run extraction (text + tables + figures)
4. Generate chunk summaries via LLM
5. Embed summaries via OpenAI, store chunks + embeddings in `chunks` table
6. Update document status to `ready` (or `failed` with error)

Runs extraction as a background task (FastAPI `BackgroundTasks` or `asyncio.to_thread`).

### 8. React Frontend (`frontend/`)

Minimal admin UI built with Vite + React + TypeScript:

- **Login page**: Username/password form, stores JWT in localStorage
- **Documents page**: Table listing all documents (name, status, date, chunk count). Upload button triggers file picker. Delete button with confirmation.
- **Document detail page**: Shows extraction status, chunk count, and basic metadata.

UI library: Keep it simple - either `shadcn/ui` or plain Tailwind CSS. No heavy component library.

---

## Dependencies

### Python (`pyproject.toml`)

```toml
[project]
name = "cpnh-research-assistant"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.32",
    "slack-bolt>=1.21",
    "langchain>=0.3",
    "langchain-openai>=0.3",
    "langchain-community>=0.3",
    "langchain-postgres>=0.0.12",
    "pgvector>=0.3",
    "asyncpg>=0.30",
    "sqlalchemy[asyncio]>=2.0",
    "alembic>=1.14",
    "unstructured[pdf]>=0.16",
    "beautifulsoup4>=4.12",
    "trafilatura>=1.12",
    "pydantic-settings>=2.6",
    "python-jose[cryptography]>=3.3",
    "passlib[bcrypt]>=1.7",
    "python-multipart>=0.0.12",
    "tiktoken>=0.8",
    "httpx>=0.28",
]

[project.optional-dependencies]
dev = ["pytest", "pytest-asyncio", "ruff", "mypy"]
```

### Frontend (`package.json`)

```
react, react-dom, react-router-dom, axios, tailwindcss, vite, typescript
```

---

## Data Flow

### Document Ingestion

```
Back-office upload (or Slack file_shared)
  -> Save PDF to data/pdfs/{id}.pdf
  -> extraction/pdf_extractor.py: partition_pdf() -> raw elements
  -> extraction/chunker.py: chunk text (3800 char target)
  -> LLM: summarize each chunk (for better embeddings)
  -> OpenAI: embed summaries -> 1536-dim vectors
  -> INSERT into chunks table (content, summary, embedding, metadata)
  -> Update document status -> "ready"
```

### Question Answering (Slack)

```
User @mentions bot or sends DM
  -> slack/handlers.py: extract question text
  -> rag/retriever.py: embed question via OpenAI
  -> SELECT from chunks ORDER BY embedding <=> query_vec LIMIT k
  -> Return original full-text chunks as context
  -> rag/chain.py: LLM generates answer from context + question
  -> slack/formatters.py: format as Slack blocks with citations
  -> Post reply in thread
```

---

## Implementation Order

### Phase 1: Project Scaffold
- Initialize git repo
- Create directory structure
- Write `pyproject.toml`, `.env.example`, `.gitignore`
- Set up `uv` virtual environment
- Write `config.py` with pydantic-settings
- Set up `docker-compose.yml` with PostgreSQL + pgvector container
- Set up SQLAlchemy async models + Alembic migrations
- Create initial migration (users, documents, chunks tables + pgvector extension)

### Phase 2: Extraction Pipeline
- Implement `chunker.py` (text splitting logic)
- Implement `pdf_extractor.py` (unstructured + LLM table extraction)
- Implement `html_extractor.py` (beautifulsoup + trafilatura)
- Test with sample PDFs

### Phase 3: RAG Pipeline
- Implement `embeddings.py` (OpenAI wrapper)
- Implement `vectorstore.py` (pgvector insert/search operations)
- Implement `retriever.py` (custom LangChain retriever over pgvector)
- Implement `chain.py` (RAG chain with conversational prompt)
- Implement `documents/manager.py` (orchestration)
- Test: ingest a PDF, ask a question, verify answer

### Phase 4: Back-Office API
- Implement `api/auth.py` (register, login, JWT)
- Implement `api/documents.py` (CRUD + upload)
- Implement `api/app.py` (FastAPI app factory)
- Test API endpoints with curl/httpie

### Phase 5: React Frontend
- Scaffold Vite + React + TypeScript project
- Build Login page with JWT flow
- Build Documents page (list + upload + delete)
- Build Document detail page
- Connect to FastAPI backend
- Build React for production, serve from FastAPI

### Phase 6: Slack Bot
- Implement `slack/bot.py` (Bolt + Socket Mode)
- Implement `slack/handlers.py` (mention, DM handlers)
- Implement `slack/formatters.py` (Block Kit formatting)
- Integrate with RAG pipeline
- Test in Slack workspace

### Phase 7: Integration & Deployment
- Finalize `Dockerfile` and `docker-compose.yml` (app + postgres)
- End-to-end testing
- Write README with setup instructions

---

## Slack App Setup

Create at https://api.slack.com/apps:

1. Enable **Socket Mode** -> generate App-Level Token (`xapp-...`)
2. **Bot Token Scopes**: `app_mentions:read`, `chat:write`, `files:read`, `im:read`, `im:history`, `channels:history`
3. **Event Subscriptions**: `app_mention`, `message.im`
4. Install to workspace -> get Bot Token (`xoxb-...`)

Socket Mode is ideal for MVP: no public URL, no SSL, works behind firewalls.

---

## Verification Plan

- [ ] `docker compose up` starts PostgreSQL + app
- [ ] `uv run python -m cpnh_assistant` starts both FastAPI and Slack bot
- [ ] Alembic migrations run cleanly, pgvector extension enabled
- [ ] Can register/login via the React UI
- [ ] Can upload a PDF via the back-office
- [ ] Document shows "processing" then "ready" status
- [ ] Chunks with embeddings appear in the `chunks` table
- [ ] Mentioning the bot in Slack with a question returns a relevant answer
- [ ] DM to the bot works the same way
- [ ] Deleting a document cascades to remove its chunks
- [ ] Bot handles "no documents indexed" gracefully
- [ ] Docker compose brings up the full stack (app + postgres)
