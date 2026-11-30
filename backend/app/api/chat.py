from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.deps import AuthenticatedUser, DBSession
from app.models import Conversation, Message
from app.schemas import ChatRequest, ChatResponse, Citation, SearchRequest
from app.services.agents import knowledge_graph
from app.services.vectorstore import vector_store

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
async def chat(payload: ChatRequest, user: AuthenticatedUser, db: DBSession) -> ChatResponse:
    conversation = (
        await db.scalar(
            select(Conversation).where(
                Conversation.id == payload.conversation_id, Conversation.owner_id == user.id
            )
        )
        if payload.conversation_id
        else None
    )
    if payload.conversation_id and conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conversation is None:
        conversation = Conversation(owner_id=user.id, title=payload.message[:120])
        db.add(conversation)
        await db.flush()
    db.add(Message(conversation_id=conversation.id, role="user", content=payload.message))
    state = await knowledge_graph.invoke(db, user.id, payload.message)
    citations = [Citation.model_validate(citation) for citation in state.citations]
    db.add(
        Message(
            conversation_id=conversation.id,
            role="assistant",
            content=state.answer,
            citations=[citation.model_dump(mode="json") for citation in citations],
            metadata_={
                "route": state.route,
                "provider": state.provider,
                "provider_warning": state.provider_warning,
            },
        )
    )
    await db.commit()
    return ChatResponse(
        conversation_id=conversation.id,
        message=state.answer,
        citations=citations,
        route=state.route,
        provider=state.provider,
    )


@router.get("/conversations")
async def conversations(
    user: AuthenticatedUser,
    db: DBSession,
    limit: int = Query(20, ge=1, le=100),
):
    items = (
        await db.scalars(
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .where(Conversation.owner_id == user.id)
            .order_by(Conversation.updated_at.desc())
            .limit(limit)
        )
    ).all()
    return [
        {
            "id": item.id,
            "title": item.title,
            "updated_at": item.updated_at,
            "messages": [
                {
                    "id": message.id,
                    "role": message.role,
                    "content": message.content,
                    "citations": message.citations,
                    "created_at": message.created_at,
                }
                for message in item.messages
            ],
        }
        for item in items
    ]


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: UUID, user: AuthenticatedUser, db: DBSession
) -> None:
    item = await db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id, Conversation.owner_id == user.id
        )
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    await db.delete(item)
    await db.commit()


search_router = APIRouter(prefix="/search", tags=["search"])


@search_router.post("")
async def search(payload: SearchRequest, user: AuthenticatedUser):
    return [
        {
            "id": hit.chunk_id,
            "chunk_id": hit.chunk_id,
            "document_id": hit.document_id,
            "text": hit.text,
            "score": hit.score,
            **{
                key: value
                for key, value in hit.payload.items()
                if key not in {"text", "document_id", "owner_id"}
            },
        }
        for hit in await vector_store.search(payload.query, user.id, payload.limit, payload.hybrid)
    ]
