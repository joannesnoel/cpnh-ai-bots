"""pgvector-backed vector store operations."""

import logging
import uuid

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from cpnh_assistant.models.chunk import Chunk
from cpnh_assistant.rag.embeddings import get_embeddings_sync, get_single_embedding

logger = logging.getLogger(__name__)


async def store_chunks_with_embeddings(
    session: AsyncSession,
    document_id: uuid.UUID,
    chunks: list[dict],
) -> int:
    """Store chunks and their embeddings in PostgreSQL.

    Args:
        session: Database session.
        document_id: UUID of the parent document.
        chunks: List of dicts with keys: content, summary, chunk_type, page_number.

    Returns:
        Number of chunks stored.
    """
    # Generate embeddings from summaries (or content if no summary)
    texts_to_embed = [c.get("summary") or c["content"] for c in chunks]
    embeddings = get_embeddings_sync(texts_to_embed)

    for chunk_data, embedding in zip(chunks, embeddings):
        chunk = Chunk(
            document_id=document_id,
            content=chunk_data["content"],
            summary=chunk_data.get("summary"),
            chunk_type=chunk_data.get("chunk_type", "text"),
            page_number=chunk_data.get("page_number"),
            embedding=embedding,
        )
        session.add(chunk)

    await session.flush()
    logger.info("Stored %d chunks for document %s", len(chunks), document_id)
    return len(chunks)


async def similarity_search(
    session: AsyncSession,
    query: str,
    *,
    top_k: int = 5,
    document_ids: list[uuid.UUID] | None = None,
) -> list[Chunk]:
    """Search for similar chunks using pgvector cosine distance.

    Args:
        session: Database session.
        query: The search query text.
        top_k: Number of results to return.
        document_ids: Optional filter to specific documents.

    Returns:
        List of Chunk objects ordered by similarity.
    """
    query_embedding = await get_single_embedding(query)

    stmt = (
        select(Chunk)
        .options(selectinload(Chunk.document))
        .order_by(Chunk.embedding.cosine_distance(query_embedding))
        .limit(top_k)
    )

    if document_ids:
        stmt = stmt.where(Chunk.document_id.in_(document_ids))

    result = await session.execute(stmt)
    return list(result.scalars().all())


async def delete_document_chunks(session: AsyncSession, document_id: uuid.UUID) -> int:
    """Delete all chunks for a document. Returns count deleted."""
    from sqlalchemy import delete

    result = await session.execute(
        delete(Chunk).where(Chunk.document_id == document_id)
    )
    return result.rowcount
