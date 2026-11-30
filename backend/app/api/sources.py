from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException
from sqlalchemy import select

from app.api.deps import AuthenticatedUser, DBSession
from app.database import SessionLocal
from app.models import IngestJob, JobStatus, Source
from app.schemas import IngestJobResponse, SourceCreate, SourceResponse
from app.services.connectors import connector_for, connector_statuses
from app.services.processing import ProcessingService

router = APIRouter(prefix="/sources", tags=["sources"])


async def run_ingest_job(job_id: UUID) -> None:
    async with SessionLocal() as session:
        job = await session.get(IngestJob, job_id)
        if job is None:
            return
        source = await session.get(Source, job.source_id)
        if source is None:
            job.status = JobStatus.failed
            job.error = "Source was deleted before ingestion"
            await session.commit()
            return
        try:
            await ProcessingService(session).ingest_source(source, job)
        except Exception:
            # Ingest service persists a readable failure state before propagating.
            await session.rollback()


@router.get("/connectors")
async def connectors(user: AuthenticatedUser):
    return connector_statuses()


@router.post("", response_model=SourceResponse, status_code=201)
async def create_source(payload: SourceCreate, user: AuthenticatedUser, db: DBSession):
    if not any(
        value in payload.kind.lower()
        for value in (
            "local",
            "file",
            "directory",
            "download",
            "git",
            "onedrive",
            "outlook",
            "email",
            "pst",
        )
    ):
        raise HTTPException(status_code=400, detail=f"Unsupported source kind: {payload.kind}")
    try:
        connector_for(payload.kind, payload.uri, payload.config)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    source = Source(
        owner_id=user.id,
        kind=payload.kind.lower(),
        name=payload.name,
        uri=payload.uri or str(payload.config.get("path") or payload.config.get("url") or ""),
        config=payload.config,
    )
    db.add(source)
    await db.commit()
    await db.refresh(source)
    return SourceResponse.model_validate(source)


@router.get("", response_model=list[SourceResponse])
async def list_sources(user: AuthenticatedUser, db: DBSession):
    sources = (
        await db.scalars(
            select(Source).where(Source.owner_id == user.id).order_by(Source.created_at.desc())
        )
    ).all()
    return [SourceResponse.model_validate(item) for item in sources]


@router.delete("/{source_id}", status_code=204)
async def delete_source(source_id: UUID, user: AuthenticatedUser, db: DBSession):
    source = await db.scalar(
        select(Source).where(Source.id == source_id, Source.owner_id == user.id)
    )
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found")
    await db.delete(source)
    await db.commit()


@router.post("/{source_id}/sync", response_model=IngestJobResponse, status_code=202)
async def sync_source(
    source_id: UUID,
    tasks: BackgroundTasks,
    user: AuthenticatedUser,
    db: DBSession,
):
    source = await db.scalar(
        select(Source).where(Source.id == source_id, Source.owner_id == user.id)
    )
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found")
    job = IngestJob(owner_id=user.id, source_id=source.id)
    db.add(job)
    await db.commit()
    await db.refresh(job)
    tasks.add_task(run_ingest_job, job.id)
    return IngestJobResponse.model_validate(job)


@router.get("/jobs/{job_id}", response_model=IngestJobResponse)
async def get_job(job_id: UUID, user: AuthenticatedUser, db: DBSession):
    job = await db.scalar(
        select(IngestJob).where(IngestJob.id == job_id, IngestJob.owner_id == user.id)
    )
    if job is None:
        raise HTTPException(status_code=404, detail="Ingest job not found")
    return IngestJobResponse.model_validate(job)


@router.get("/jobs", response_model=list[IngestJobResponse], include_in_schema=False)
async def list_jobs(user: AuthenticatedUser, db: DBSession):
    jobs = (
        await db.scalars(
            select(IngestJob)
            .where(IngestJob.owner_id == user.id)
            .order_by(IngestJob.created_at.desc())
            .limit(100)
        )
    ).all()
    return [IngestJobResponse.model_validate(item) for item in jobs]
