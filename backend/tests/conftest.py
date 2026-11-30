import os
from pathlib import Path

os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{Path.cwd() / 'test-knowledge.db'}"
os.environ["SECRET_KEY"] = "test-secret-key-with-at-least-thirty-two-characters"
os.environ["EMBEDDING_MODEL"] = "deterministic"
os.environ["MODEL_PROVIDER"] = "deterministic"
os.environ["QDRANT_URL"] = ""
os.environ["BOOTSTRAP_ADMIN_EMAIL"] = ""
os.environ["BOOTSTRAP_ADMIN_PASSWORD"] = ""

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.database import Base, engine
from app.main import app, bootstrap_database


@pytest_asyncio.fixture(autouse=True)
async def database():
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
    await bootstrap_database()
    yield
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client(database):
    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=True),
        base_url="http://test",
    ) as session:
        yield session


@pytest_asyncio.fixture
async def auth_headers(client: AsyncClient):
    registration = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "person@example.com",
            "password": "correct-horse-battery",
            "display_name": "Test Person",
        },
    )
    assert registration.status_code == 201
    login = await client.post(
        "/api/v1/auth/token",
        data={"username": "person@example.com", "password": "correct-horse-battery"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}
