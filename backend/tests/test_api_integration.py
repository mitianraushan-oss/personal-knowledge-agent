import pytest


@pytest.mark.asyncio
async def test_auth_document_search_chat_with_citations(client, auth_headers):
    upload = await client.post(
        "/api/v1/documents/upload",
        headers=auth_headers,
        files=[
            (
                "files",
                (
                    "project-plan.md",
                    b"# Project plan\n"
                    b"The Atlas migration launches on 15 March 2027. "
                    b"The owner is Morgan Lee.",
                    "text/markdown",
                ),
            )
        ],
    )
    assert upload.status_code == 201, upload.text
    document = upload.json()[0]

    search = await client.post(
        "/api/v1/search",
        headers=auth_headers,
        json={"query": "When does Atlas launch?", "limit": 5},
    )
    assert search.status_code == 200
    assert search.json()
    assert search.json()[0]["document_id"] == document["id"]

    reply = await client.post(
        "/api/v1/chat",
        headers=auth_headers,
        json={"message": "When does the Atlas migration launch?"},
    )
    assert reply.status_code == 200, reply.text
    payload = reply.json()
    assert payload["provider"] == "deterministic"
    assert payload["citations"][0]["document_id"] == document["id"]
    assert "15 March 2027" in payload["message"]


@pytest.mark.asyncio
async def test_memory_timeline_graph_and_rbac(client, auth_headers):
    memory = await client.post(
        "/api/v1/settings/memory",
        headers=auth_headers,
        json={"key": "preferred_name", "value": "Rae", "confidence": 1},
    )
    assert memory.status_code == 201
    assert (await client.get("/api/v1/settings/memory", headers=auth_headers)).json()[0][
        "key"
    ] == "preferred_name"

    upload = await client.post(
        "/api/v1/documents/upload",
        headers=auth_headers,
        files=[("files", ("people.txt", b"Morgan Lee works with Northstar.", "text/plain"))],
    )
    assert upload.status_code == 201
    assert (await client.get("/api/v1/timeline", headers=auth_headers)).status_code == 200
    graph = await client.get("/api/v1/graph", headers=auth_headers)
    assert graph.status_code == 200
    assert graph.json()["nodes"]
    forbidden = await client.get("/api/v1/settings/users", headers=auth_headers)
    assert forbidden.status_code == 403


@pytest.mark.asyncio
async def test_users_cannot_read_other_users_documents(client, auth_headers):
    uploaded = await client.post(
        "/api/v1/documents/upload",
        headers=auth_headers,
        files=[("files", ("private.txt", b"Private user evidence", "text/plain"))],
    )
    document_id = uploaded.json()[0]["id"]
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "other@example.com",
            "password": "another-secure-password",
            "display_name": "Other",
        },
    )
    login = await client.post(
        "/api/v1/auth/token",
        data={"username": "other@example.com", "password": "another-secure-password"},
    )
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    response = await client.get(f"/api/v1/documents/{document_id}", headers=other_headers)
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_search_index_is_restored_from_database_after_restart(client, auth_headers):
    from app.database import SessionLocal
    from app.services.vectorstore import vector_store

    upload = await client.post(
        "/api/v1/documents/upload",
        headers=auth_headers,
        files=[("files", ("orbit.txt", b"The Orbit budget review is on Friday.", "text/plain"))],
    )
    document_id = upload.json()[0]["id"]
    vector_store._memory.clear()

    async with SessionLocal() as db:
        assert await vector_store.warm_from_database(db) >= 1

    search = await client.post(
        "/api/v1/search", headers=auth_headers, json={"query": "Orbit budget review"}
    )
    assert search.json()[0]["document_id"] == document_id
