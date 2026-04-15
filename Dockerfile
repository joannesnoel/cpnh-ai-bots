# --- Frontend build stage ---
FROM node:22-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install
COPY frontend/ .
RUN npm run build

# --- Backend stage ---
FROM python:3.12-slim AS backend
WORKDIR /app

# Install system deps for unstructured PDF processing
RUN apt-get update && apt-get install -y --no-install-recommends \
    libmagic1 \
    poppler-utils \
    tesseract-ocr \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Install Python dependencies
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Copy backend code
COPY backend/ backend/
COPY alembic/ alembic/
COPY alembic.ini .

# Copy frontend build
COPY --from=frontend /app/frontend/dist frontend/dist

# Create data directory
RUN mkdir -p data/pdfs

EXPOSE 8000

CMD ["uv", "run", "python", "-m", "cpnh_assistant"]
