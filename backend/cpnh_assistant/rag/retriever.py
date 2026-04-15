"""Custom LangChain retriever over pgvector."""

import uuid
from typing import Any

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from cpnh_assistant.models.database import async_session
from cpnh_assistant.rag.vectorstore import similarity_search


class PgVectorRetriever(BaseRetriever):
    """LangChain retriever that queries pgvector for similar chunks."""

    top_k: int = 5
    document_ids: list[str] | None = None

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: CallbackManagerForRetrieverRun | None = None,
    ) -> list[Document]:
        import asyncio

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            # We're inside an async context — use a new thread
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor() as pool:
                return pool.submit(
                    asyncio.run, self._async_search(query)
                ).result()
        else:
            return asyncio.run(self._async_search(query))

    async def _async_search(self, query: str) -> list[Document]:
        doc_ids = (
            [uuid.UUID(did) for did in self.document_ids]
            if self.document_ids
            else None
        )

        async with async_session() as session:
            chunks = await similarity_search(
                session,
                query,
                top_k=self.top_k,
                document_ids=doc_ids,
            )

        return [
            Document(
                page_content=chunk.content,
                metadata={
                    "chunk_id": str(chunk.id),
                    "document_id": str(chunk.document_id),
                    "chunk_type": chunk.chunk_type,
                    "page_number": chunk.page_number,
                },
            )
            for chunk in chunks
        ]
