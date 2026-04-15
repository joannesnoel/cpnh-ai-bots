"""OpenAI embeddings wrapper with batching support."""

import logging

from openai import AsyncOpenAI, OpenAI

from cpnh_assistant.config import settings

logger = logging.getLogger(__name__)

BATCH_SIZE = 100


def get_embeddings_sync(texts: list[str]) -> list[list[float]]:
    """Generate embeddings synchronously (for use in background ingestion tasks)."""
    client = OpenAI(api_key=settings.openai_api_key)
    all_embeddings: list[list[float]] = []

    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i : i + BATCH_SIZE]
        response = client.embeddings.create(
            input=batch,
            model=settings.openai_embedding_model,
        )
        batch_embeddings = [item.embedding for item in response.data]
        all_embeddings.extend(batch_embeddings)
        logger.info("Embedded batch %d-%d of %d texts", i, i + len(batch), len(texts))

    return all_embeddings


async def get_single_embedding(text: str) -> list[float]:
    """Generate an embedding for a single text asynchronously."""
    client = AsyncOpenAI(api_key=settings.openai_api_key)
    response = await client.embeddings.create(
        input=[text],
        model=settings.openai_embedding_model,
    )
    return response.data[0].embedding
