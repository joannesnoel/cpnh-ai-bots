"""Document management routes — upload, list, delete, reprocess."""

import asyncio
import uuid
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from cpnh_assistant.api.deps import get_current_user, get_db
from cpnh_assistant.config import settings
from cpnh_assistant.documents.manager import (
    delete_document,
    get_document,
    list_documents,
    process_document,
)
from cpnh_assistant.models.database import async_session
from cpnh_assistant.models.document import Document
from cpnh_assistant.models.user import User

router = APIRouter(prefix="/api/documents", tags=["documents"])


class DocumentResponse(BaseModel):
    id: str
    filename: str
    content_type: str | None
    status: str
    error_message: str | None
    chunk_count: int | None
    uploaded_by: str | None
    uploaded_at: datetime
    processed_at: datetime | None

    class Config:
        from_attributes = True


def _doc_to_response(doc) -> DocumentResponse:
    return DocumentResponse(
        id=str(doc.id),
        filename=doc.filename,
        content_type=doc.content_type,
        status=doc.status,
        error_message=doc.error_message,
        chunk_count=doc.chunk_count,
        uploaded_by=str(doc.uploaded_by) if doc.uploaded_by else None,
        uploaded_at=doc.uploaded_at,
        processed_at=doc.processed_at,
    )


async def _background_ingest(
    document_id: str, file_path: str, content_type: str
):
    """Run document ingestion in background with its own session."""
    async with async_session() as session:
        await process_document(
            session,
            uuid.UUID(document_id),
            Path(file_path),
            content_type,
        )


@router.get("", response_model=list[DocumentResponse])
async def list_docs(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    docs = await list_documents(db)
    return [_doc_to_response(d) for d in docs]


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_doc(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = await get_document(db, uuid.UUID(document_id))
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return _doc_to_response(doc)


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_202_ACCEPTED)
async def upload_document(
    file: UploadFile,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    # Determine content type
    suffix = Path(file.filename).suffix.lower()
    if suffix == ".pdf":
        content_type = "pdf"
    elif suffix in (".html", ".htm"):
        content_type = "html"
    else:
        raise HTTPException(status_code=400, detail="Only PDF and HTML files are supported")

    # Save to temp file
    with NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    # Create document record with pending status
    doc = Document(
        filename=file.filename,
        content_type=content_type,
        status="pending",
        uploaded_by=user.id,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    # Run ingestion in background (uses its own session)
    background_tasks.add_task(
        _background_ingest, str(doc.id), tmp_path, content_type
    )

    return _doc_to_response(doc)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_doc(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    deleted = await delete_document(db, uuid.UUID(document_id))
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found")


@router.post("/{document_id}/reprocess", response_model=DocumentResponse)
async def reprocess_document(
    document_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = await get_document(db, uuid.UUID(document_id))
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Find existing file
    file_path = None
    for ext in ("pdf", "html"):
        p = settings.pdf_dir / f"{document_id}.{ext}"
        if p.exists():
            file_path = str(p)
            break

    if not file_path:
        raise HTTPException(status_code=404, detail="Source file not found on disk")

    # Reset status
    doc.status = "pending"
    doc.error_message = None
    await db.commit()

    background_tasks.add_task(
        _background_ingest, str(doc.id), file_path, doc.content_type or "pdf"
    )

    return _doc_to_response(doc)
