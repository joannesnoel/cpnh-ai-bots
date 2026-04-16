"""RAG chain for question answering over scientific literature."""

import logging
import uuid
from dataclasses import dataclass

from langchain_core.documents import Document
from openai import AsyncOpenAI

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from cpnh_assistant.config import settings
from cpnh_assistant.models.database import make_session_factory
from cpnh_assistant.rag.vectorstore import similarity_search

logger = logging.getLogger(__name__)

RAG_SYSTEM_PROMPT = """\
You are a scientific research assistant for Cornell-CPNH. Answer questions \
based on context extracted from scientific literature.

Guidelines:
- Be precise and cite specific findings from the context.
- If the context doesn't contain enough information, say so clearly.
- When relevant, mention which document or section the information comes from.
- Use clear, academic language appropriate for researchers."""

RAG_CONTEXT_TEMPLATE = """\
Use the following context extracted from scientific literature to answer the question.

Context:
{context}"""


@dataclass
class RAGResponse:
    answer: str
    sources: list[Document]


def _format_context(docs: list[Document]) -> str:
    formatted = []
    for i, doc in enumerate(docs, 1):
        doc_name = doc.metadata.get("document_name", "Unknown")
        chunk_type = doc.metadata.get("chunk_type", "text")
        prefix = f"[Source {i} | {doc_name} | {chunk_type}]"
        formatted.append(f"{prefix}\n{doc.page_content}")
    return "\n\n---\n\n".join(formatted)


async def ask_question(
    question: str,
    *,
    top_k: int = 5,
    document_ids: list[str] | None = None,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
    conversation_history: list[dict[str, str]] | None = None,
) -> RAGResponse:
    """Ask a question against the indexed documents.

    Retrieves relevant chunks via pgvector, then calls OpenAI directly.
    Fully async — no event loop conflicts.

    Pass session_factory when calling from a non-default event loop (e.g. the Slack bot).
    Pass conversation_history as a list of {"role": ..., "content": ...} dicts
    to enable multi-turn conversation.
    """
    logger.info("Processing question: %s", question[:100])

    if session_factory is None:
        session_factory = make_session_factory()

    doc_id_uuids = (
        [uuid.UUID(did) for did in document_ids] if document_ids else None
    )

    # Retrieve relevant chunks
    async with session_factory() as session:
        chunks = await similarity_search(
            session, question, top_k=top_k, document_ids=doc_id_uuids
        )

    sources = [
        Document(
            page_content=chunk.content,
            metadata={
                "chunk_id": str(chunk.id),
                "document_id": str(chunk.document_id),
                "document_name": chunk.document.filename if chunk.document else "Unknown",
                "chunk_type": chunk.chunk_type,
                "page_number": chunk.page_number,
            },
        )
        for chunk in chunks
    ]

    if not sources:
        return RAGResponse(
            answer="I don't have any documents indexed yet. Please upload some documents first.",
            sources=[],
        )

    # Build messages for OpenAI
    context = _format_context(sources)
    messages: list[dict[str, str]] = [
        {"role": "system", "content": RAG_SYSTEM_PROMPT},
        {"role": "system", "content": RAG_CONTEXT_TEMPLATE.format(context=context)},
    ]

    # Include prior conversation turns so the model has thread context
    if conversation_history:
        messages.extend(conversation_history)

    messages.append({"role": "user", "content": question})

    client = AsyncOpenAI(api_key=settings.openai_api_key)
    response = await client.chat.completions.create(
        model=settings.openai_model,
        messages=messages,
        temperature=0,
    )

    answer = response.choices[0].message.content or "No response generated."

    logger.info("Generated answer with %d sources", len(sources))
    return RAGResponse(answer=answer, sources=sources)
