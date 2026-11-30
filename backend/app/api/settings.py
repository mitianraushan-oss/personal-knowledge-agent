from uuid import UUID

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.api.deps import AdminUser, AuthenticatedUser, DBSession
from app.config import get_settings
from app.models import PersonalMemory, Role, User
from app.schemas import MemoryCreate, MemoryResponse, UserResponse
from app.services.connectors import connector_statuses
from app.services.embeddings import get_embedder
from app.services.providers import provider_status
from app.services.vectorstore import vector_store

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("")
async def settings(user: AuthenticatedUser):
    current = get_settings()
    try:
        embedding = get_embedder()
        embedding_status = {
            "configured": True,
            "name": current.embedding_model,
            "dimension": embedding.dimension,
        }
    except RuntimeError as exc:
        embedding_status = {
            "configured": False,
            "name": current.embedding_model,
            "detail": str(exc),
            "fallback": "deterministic",
        }
    return {
        "environment": current.app_env,
        "embedding": embedding_status,
        "model_provider": current.model_provider,
        "providers": provider_status(current),
        "connectors": connector_statuses(),
        "vector_store": vector_store.status(),
    }


@router.get("/memory", response_model=list[MemoryResponse])
async def memories(user: AuthenticatedUser, db: DBSession):
    items = (
        await db.scalars(
            select(PersonalMemory)
            .where(PersonalMemory.owner_id == user.id)
            .order_by(PersonalMemory.created_at.desc())
        )
    ).all()
    return [MemoryResponse.model_validate(item) for item in items]


@router.post("/memory", response_model=MemoryResponse, status_code=201)
async def create_memory(payload: MemoryCreate, user: AuthenticatedUser, db: DBSession):
    memory = PersonalMemory(owner_id=user.id, **payload.model_dump())
    db.add(memory)
    await db.commit()
    await db.refresh(memory)
    return MemoryResponse.model_validate(memory)


@router.delete("/memory/{memory_id}", status_code=204)
async def delete_memory(memory_id: UUID, user: AuthenticatedUser, db: DBSession):
    memory = await db.scalar(
        select(PersonalMemory).where(
            PersonalMemory.id == memory_id, PersonalMemory.owner_id == user.id
        )
    )
    if memory is None:
        raise HTTPException(status_code=404, detail="Memory not found")
    await db.delete(memory)
    await db.commit()


@router.get("/users", response_model=list[UserResponse])
async def list_users(admin: AdminUser, db: DBSession):
    users = (await db.scalars(select(User).order_by(User.created_at))).all()
    return [
        UserResponse(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            role=user.role.name if user.role else "user",
        )
        for user in users
    ]


@router.put("/users/{user_id}/role/{role_name}", response_model=UserResponse)
async def set_role(user_id: UUID, role_name: str, admin: AdminUser, db: DBSession):
    target = await db.get(User, user_id)
    role = await db.scalar(select(Role).where(Role.name == role_name.lower()))
    if target is None or role is None:
        raise HTTPException(status_code=404, detail="User or role not found")
    target.role = role
    await db.commit()
    return UserResponse(
        id=target.id,
        email=target.email,
        display_name=target.display_name,
        role=role.name,
    )
