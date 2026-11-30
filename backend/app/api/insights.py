from datetime import datetime

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.api.deps import AuthenticatedUser, DBSession
from app.models import Chunk, Document, Entity, IngestJob, JobStatus, Message, Relation, Source

router = APIRouter(tags=["insights"])


@router.get("/timeline")
async def timeline(
    user: AuthenticatedUser,
    db: DBSession,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = Query(100, ge=1, le=500),
):
    document_query = select(Document).where(Document.owner_id == user.id)
    message_query = (
        select(Message).join(Message.conversation).where(Message.conversation.has(owner_id=user.id))
    )
    if start:
        document_query = document_query.where(Document.created_at >= start)
        message_query = message_query.where(Message.created_at >= start)
    if end:
        document_query = document_query.where(Document.created_at <= end)
        message_query = message_query.where(Message.created_at <= end)
    documents = (
        await db.scalars(document_query.order_by(Document.created_at.desc()).limit(limit))
    ).all()
    messages = (
        await db.scalars(message_query.order_by(Message.created_at.desc()).limit(limit))
    ).all()
    events = [
        {
            "timestamp": item.created_at,
            "type": "document",
            "id": item.id,
            "title": item.title,
            "uri": item.uri,
        }
        for item in documents
    ] + [
        {
            "timestamp": item.created_at,
            "type": "message",
            "id": item.id,
            "title": item.role,
            "uri": "",
            "preview": item.content[:200],
        }
        for item in messages
    ]
    return sorted(events, key=lambda item: item["timestamp"], reverse=True)[:limit]


@router.get("/graph")
async def graph(
    user: AuthenticatedUser,
    db: DBSession,
    limit: int = Query(250, ge=1, le=1000),
):
    entities = (
        await db.scalars(select(Entity).where(Entity.owner_id == user.id).limit(limit))
    ).all()
    entity_ids = [entity.id for entity in entities]
    relations = (
        await db.scalars(
            select(Relation).where(
                Relation.owner_id == user.id,
                Relation.source_entity_id.in_(entity_ids),
                Relation.target_entity_id.in_(entity_ids),
            )
        )
    ).all()
    return {
        "nodes": [
            {"id": item.id, "label": item.name, "kind": item.kind, "aliases": item.aliases}
            for item in entities
        ],
        "edges": [
            {
                "id": item.id,
                "source": item.source_entity_id,
                "target": item.target_entity_id,
                "kind": item.kind,
                "weight": item.weight,
                "chunk_id": item.source_chunk_id,
            }
            for item in relations
        ],
    }


@router.get("/analytics")
async def analytics(user: AuthenticatedUser, db: DBSession):
    queries = {
        "documents": select(func.count(Document.id)).where(Document.owner_id == user.id),
        "chunks": select(func.count(Chunk.id)).join(Document).where(Document.owner_id == user.id),
        "sources": select(func.count(Source.id)).where(Source.owner_id == user.id),
        "entities": select(func.count(Entity.id)).where(Entity.owner_id == user.id),
        "relations": select(func.count(Relation.id)).where(Relation.owner_id == user.id),
        "successful_ingests": select(func.count(IngestJob.id)).where(
            IngestJob.owner_id == user.id, IngestJob.status == JobStatus.completed
        ),
    }
    return {key: int((await db.scalar(query)) or 0) for key, query in queries.items()}
