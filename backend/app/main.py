import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.api import auth, chat, documents, health, insights, settings, sources
from app.config import get_settings
from app.database import SessionLocal, init_db
from app.models import Role, User
from app.observability import configure_observability
from app.security import hash_password
from app.services.vectorstore import vector_store

logger = logging.getLogger(__name__)
current_settings = get_settings()


async def bootstrap_database() -> None:
    async with SessionLocal() as db:
        role_names = {"admin", "user", "analyst"}
        existing = {role.name for role in (await db.scalars(select(Role))).all()}
        for name in role_names - existing:
            db.add(Role(name=name))
        await db.commit()
        if current_settings.bootstrap_admin_email and current_settings.bootstrap_admin_password:
            admin = await db.scalar(
                select(User).where(User.email == current_settings.bootstrap_admin_email.lower())
            )
            if admin is None:
                role = await db.scalar(select(Role).where(Role.name == "admin"))
                db.add(
                    User(
                        email=current_settings.bootstrap_admin_email.lower(),
                        display_name="Administrator",
                        password_hash=hash_password(current_settings.bootstrap_admin_password),
                        role=role,
                    )
                )
                await db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    await bootstrap_database()
    async with SessionLocal() as db:
        restored = await vector_store.warm_from_database(db)
    if restored:
        logger.info("Restored %d chunks into the in-process vector index", restored)
    yield


app = FastAPI(
    title=current_settings.app_name,
    version="0.1.0",
    docs_url="/docs" if current_settings.app_env != "production" else None,
    redoc_url=None,
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=current_settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
configure_observability(app)
app.include_router(health.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(chat.router, prefix="/api/v1")
app.include_router(chat.search_router, prefix="/api/v1")
app.include_router(documents.router, prefix="/api/v1")
app.include_router(sources.router, prefix="/api/v1")
app.include_router(insights.router, prefix="/api/v1")
app.include_router(settings.router, prefix="/api/v1")


@app.exception_handler(Exception)
async def unhandled_exception(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled request failure: %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
