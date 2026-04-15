"""Document lifecycle management — ingestion, processing, deletion."""

import logging
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from openai import OpenAI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cpnh_assistant.config import settings
from cpnh_assistant.extraction.html_extractor import extract_html
from cpnh_assistant.extraction.pdf_extractor import extract_pdf
from cpnh_assistant.models.document import Document
from cpnh_assistant.rag.vectorstore import store_chunks_with_embeddings

logger = logging.getLogger(__name__)


def _summarize_chunk(client: OpenAI, content: str) -> str:
    """Generate a concise summary of a chunk for better embedding quality."""
    response = client.chat.completions.create(
        model=settings.openai_model,
        messages=[
            {
                "role": "system",
                "content": (
                    "Summarize the following scientific text in 2-3 sentences. "
                    "Focus on the key findings, methods, or data presented."
                ),
            },
            {"role": "user", "content": content[:3000]},
        ],
        temperature=0,
        max_tokens=200,
    )
    return response.choices[0].message.content or content[:200]


async def process_document(
    session: AsyncSession,
    document_id: uuid.UUID,
    file_path: Path,
    content_type: str = "pdf",
) -> Document:
    """Process an existing document record: extract, summarize, embed, and store.

    The Document row must already exist in the database.
    """
    result = await session.execute(select(Document).where(Document.id == document_id))
    doc = result.scalar_one()

    # Copy file to data directory
    dest = settings.pdf_dir / f"{doc.id}.{content_type}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if str(file_path) != str(dest):
        shutil.copy2(file_path, dest)

    doc.status = "processing"
    await session.commit()

    try:
        # Extract content
        if content_type == "pdf":
            chunk_results = extract_pdf(str(dest))
        elif content_type == "html":
            html_content = dest.read_text(encoding="utf-8")
            chunk_results = extract_html(html_content)
        else:
            raise ValueError(f"Unsupported content type: {content_type}")

        if not chunk_results:
            raise ValueError("No content extracted from document")

        # Summarize chunks
        client = OpenAI(api_key=settings.openai_api_key)
        chunk_dicts = []
        for cr in chunk_results:
            summary = _summarize_chunk(client, cr.content)
            chunk_dicts.append(
                {
                    "content": cr.content,
                    "summary": summary,
                    "chunk_type": cr.chunk_type,
                    "page_number": cr.page_number,
                }
            )

        # Store embeddings
        count = await store_chunks_with_embeddings(session, doc.id, chunk_dicts)

        doc.status = "ready"
        doc.chunk_count = count
        doc.processed_at = datetime.now(timezone.utc)
        doc.error_message = None

        logger.info("Document %s processed successfully: %d chunks", doc.id, count)

    except Exception as e:
        logger.exception("Failed to process document %s", doc.id)
        doc.status = "failed"
        doc.error_message = str(e)

    await session.commit()
    return doc


async def delete_document(session: AsyncSession, document_id: uuid.UUID) -> bool:
    """Delete a document and all its chunks."""
    result = await session.execute(
        select(Document).where(Document.id == document_id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        return False

    # Delete file from disk
    for ext in ("pdf", "html"):
        fp = settings.pdf_dir / f"{document_id}.{ext}"
        if fp.exists():
            fp.unlink()

    await session.delete(doc)
    await session.commit()
    logger.info("Deleted document %s", document_id)
    return True


async def list_documents(session: AsyncSession) -> list[Document]:
    """List all documents ordered by upload date."""
    result = await session.execute(
        select(Document).order_by(Document.uploaded_at.desc())
    )
    return list(result.scalars().all())


async def get_document(session: AsyncSession, document_id: uuid.UUID) -> Document | None:
    """Get a single document by ID."""
    result = await session.execute(
        select(Document).where(Document.id == document_id)
    )
    return result.scalar_one_or_none()
