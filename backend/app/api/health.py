from typing import Any

from fastapi import APIRouter

from app.database import check_database
from app.observability import metrics_response
from app.services.providers import provider_status
from app.services.vectorstore import vector_store

router = APIRouter(tags=["operations"])


@router.get("/health/live")
async def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready")
async def ready() -> dict[str, Any]:
    database = await check_database()
    return {
        "status": "ready" if database else "degraded",
        "database": "ok" if database else "unavailable",
        "vector_store": vector_store.status(),
        "model_providers": provider_status(),
    }


router.add_api_route("/metrics", metrics_response, methods=["GET"], include_in_schema=True)
