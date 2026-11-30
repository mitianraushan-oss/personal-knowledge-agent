from uuid import UUID

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from sqlalchemy import select

from app.api.deps import AuthenticatedUser, DBSession
from app.config import get_settings
from app.models import Document
from app.schemas import DocumentResponse
from app.services.connectors import SourceItem
from app.services.processing import ProcessingService

router = APIRouter(prefix="/documents", tags=["documents"])
UPLOAD_FILES = File(...)


@router.post("/upload", response_model=list[DocumentResponse], status_code=201)
async def upload(
    user: AuthenticatedUser,
    db: DBSession,
    files: list[UploadFile] = UPLOAD_FILES,
) -> list[DocumentResponse]:
    processor = ProcessingService(db)
    created_before = {
        item.id
        for item in (await db.scalars(select(Document).where(Document.owner_id == user.id))).all()
    }
    max_bytes = get_settings().max_upload_bytes
    for uploaded in files:
        data = await uploaded.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise HTTPException(status_code=413, detail=f"{uploaded.filename} exceeds upload limit")
        await processor.process_item(
            SourceItem(
                uri=f"upload://{uploaded.filename}",
                name=uploaded.filename or "upload",
                data=data,
                mime_type=uploaded.content_type,
            ),
            user.id,
            None,
        )
    await db.commit()
    documents = (
        await db.scalars(
            select(Document)
            .where(Document.owner_id == user.id)
            .order_by(Document.created_at.desc())
        )
    ).all()
    new_documents = [item for item in documents if item.id not in created_before]
    return [DocumentResponse.model_validate(item) for item in new_documents]


@router.get("", response_model=list[DocumentResponse])
async def list_documents(
    user: AuthenticatedUser,
    db: DBSession,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    documents = (
        await db.scalars(
            select(Document)
            .where(Document.owner_id == user.id)
            .order_by(Document.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
    ).all()
    return [DocumentResponse.model_validate(item) for item in documents]


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(document_id: UUID, user: AuthenticatedUser, db: DBSession):
    document = await db.scalar(
        select(Document).where(Document.id == document_id, Document.owner_id == user.id)
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return DocumentResponse.model_validate(document)


@router.post("/{document_id}/reindex")
async def reindex(document_id: UUID, user: AuthenticatedUser, db: DBSession):
    try:
        chunks = await ProcessingService(db).reindex_document(document_id, user.id)
        await db.commit()
    except LookupError:
        raise HTTPException(status_code=404, detail="Document not found") from None
    return {"status": "indexed", "chunks": chunks}


@router.delete("/{document_id}", status_code=204)
async def delete_document(document_id: UUID, user: AuthenticatedUser, db: DBSession):
    if not await ProcessingService(db).delete_document(document_id, user.id):
        raise HTTPException(status_code=404, detail="Document not found")
    await db.commit()
