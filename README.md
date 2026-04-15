# Cornell-CPNH AI Research Assistant

RAG-powered scientific literature Q&A system with a Slack bot interface and web-based document management.

## Architecture

- **Backend**: Python / FastAPI + Slack Bolt
- **Frontend**: React + TypeScript + Tailwind CSS
- **Database**: PostgreSQL + pgvector
- **LLM/Embeddings**: OpenAI (GPT-4o + text-embedding-3-small)
- **Extraction**: unstructured (PDF), trafilatura (HTML)

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 22+
- Docker & Docker Compose
- OpenAI API key
- Slack app credentials (for bot functionality)

### 1. Clone and configure

```bash
cp .env.example .env
# Edit .env with your API keys and secrets
```

### 2. Start the database

```bash
docker compose up db -d
```

### 3. Run migrations

```bash
uv run alembic upgrade head
```

### 4. Build the frontend

```bash
cd frontend
npm install
npm run build
cd ..
```

### 5. Start the application

```bash
uv run python -m cpnh_assistant
```

The app will be available at http://localhost:8000.

### Full Docker deployment

```bash
docker compose up --build
```

## Slack App Setup

1. Create a new Slack app at https://api.slack.com/apps
2. Enable **Socket Mode** and generate an App-Level Token (`xapp-...`)
3. Add Bot Token Scopes: `app_mentions:read`, `chat:write`, `files:read`, `im:read`, `im:history`, `channels:history`
4. Subscribe to events: `app_mention`, `message.im`
5. Install the app to your workspace
6. Add the tokens to your `.env` file

## Usage

### Document Management (Web UI)

1. Open http://localhost:8000 and register an account
2. Upload PDF or HTML files via the Documents page
3. Documents are automatically extracted, chunked, and indexed

### Asking Questions (Slack)

- Mention the bot in a channel: `@ResearchAssistant What are the key findings on X?`
- Or send a direct message to the bot

## Project Structure

```
backend/cpnh_assistant/
  api/          - FastAPI routes (auth, documents)
  extraction/   - PDF/HTML content extraction
  models/       - SQLAlchemy database models
  rag/          - RAG pipeline (embeddings, vector search, chain)
  slack/        - Slack bot (Bolt + Socket Mode)
  documents/    - Document lifecycle management
frontend/src/   - React admin UI
alembic/        - Database migrations
```
