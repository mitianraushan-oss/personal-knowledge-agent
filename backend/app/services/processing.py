import hashlib
import re
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Chunk, Document, Entity, IngestJob, JobStatus, Relation, Source
from app.observability import INGESTS
from app.services.chunking import iter_chunks
from app.services.connectors import SourceItem, connector_for
from app.services.extraction import extract_bytes
from app.services.vectorstore import vector_store


@dataclass(slots=True)
class ProcessingResult:
    documents: int = 0
    chunks: int = 0
    attachments: int = 0
    skipped: int = 0


def _entities(text: str) -> list[tuple[str, str]]:
    candidates = re.findall(r"\b(?:[A-Z][\w-]+(?:\s+[A-Z][\w-]+){0,3})\b", text)
    ignored = {"The", "This", "A", "An", "From", "To", "Subject", "Start", "End"}
    entities: list[tuple[str, str]] = []
    for value in candidates:
        cleaned = value.strip()
        if len(cleaned) > 2 and cleaned not in ignored:
            entities.append((cleaned, "named_thing"))
    return list(dict.fromkeys(entities))[:20]


class ProcessingService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def process_item(
        self, item: SourceItem, owner_id: UUID, source_id: UUID | None
    ) -> ProcessingResult:
        extracted = item.extracted or extract_bytes(item.name, item.data, item.mime_type)
        result = ProcessingResult()
        attachments = list(zip(extracted.attachment_names, extracted.attachments, strict=True))
        for name, data in attachments:
            result = self._merge_result(
                result,
                await self.process_item(
                    SourceItem(f"{item.uri}#{name}", name, data, extracted=None),
                    owner_id,
                    source_id,
                ),
            )
            result.attachments += 1
        checksum = hashlib.sha256(
            (extracted.text + "\0" + item.uri).encode("utf-8", "replace")
        ).hexdigest()
        existing = await self.db.scalar(
            select(Document).where(Document.owner_id == owner_id, Document.checksum == checksum)
        )
        if existing:
            result.skipped += 1
            return result
        document = Document(
            owner_id=owner_id,
            source_id=source_id,
            title=extracted.title,
            uri=item.uri,
            mime_type=extracted.mime_type,
            content=extracted.text,
            checksum=checksum,
            metadata_=extracted.metadata,
            status="processing",
        )
        self.db.add(document)
        await self.db.flush()
        chunks = []
        for index, text, token_count in iter_chunks(extracted.text):
            chunk = Chunk(
                document_id=document.id,
                chunk_index=index,
                text=text,
                token_count=token_count,
                metadata_={"title": extracted.title, "uri": item.uri},
            )
            self.db.add(chunk)
            chunks.append(chunk)
        await self.db.flush()
        for chunk in chunks:
            chunk.vector_id = await vector_store.upsert(
                chunk.id,
                chunk.text,
                document.id,
                owner_id,
                {
                    "title": document.title,
                    "uri": document.uri,
                    "mime_type": document.mime_type,
                    "chunk_index": chunk.chunk_index,
                },
            )
        await self._link_entities(owner_id, chunks)
        document.status = "indexed"
        result.documents += 1
        result.chunks += len(chunks)
        return result

    async def delete_document(self, document_id: UUID, owner_id: UUID) -> bool:
        document = await self.db.scalar(
            select(Document).where(Document.id == document_id, Document.owner_id == owner_id)
        )
        if document is None:
            return False
        await vector_store.delete_document(document_id)
        await self.db.delete(document)
        return True

    async def reindex_document(self, document_id: UUID, owner_id: UUID) -> int:
        document = await self.db.scalar(
            select(Document).where(Document.id == document_id, Document.owner_id == owner_id)
        )
        if document is None:
            raise LookupError("Document not found")
        await self.db.execute(delete(Chunk).where(Chunk.document_id == document_id))
        await vector_store.delete_document(document_id)
        chunks = []
        for index, text, token_count in iter_chunks(document.content or ""):
            chunk = Chunk(
                document_id=document.id,
                chunk_index=index,
                text=text,
                token_count=token_count,
                metadata_={"title": document.title, "uri": document.uri},
            )
            self.db.add(chunk)
            chunks.append(chunk)
        await self.db.flush()
        for chunk in chunks:
            chunk.vector_id = await vector_store.upsert(chunk.id, chunk.text, document.id, owner_id)
        document.status = "indexed"
        await self._link_entities(owner_id, chunks)
        return len(chunks)

    async def ingest_source(self, source: Source, job: IngestJob) -> ProcessingResult:
        job.status = JobStatus.running
        await self.db.commit()
        aggregate = ProcessingResult()
        try:
            connector = connector_for(source.kind, source.uri, source.config)
            items = await connector.collect()
            for item in items:
                try:
                    aggregate = self._merge_result(
                        aggregate, await self.process_item(item, source.owner_id, source.id)
                    )
                    await self.db.commit()
                    INGESTS.labels("success").inc()
                except Exception as exc:
                    await self.db.rollback()
                    job.error = f"{item.name}: {exc}"
                    INGESTS.labels("error").inc()
            await self.db.refresh(job)
            job.status = (
                JobStatus.failed if job.error and aggregate.documents == 0 else JobStatus.completed
            )
            job.progress = 100
            job.result = {
                "documents": aggregate.documents,
                "chunks": aggregate.chunks,
                "attachments": aggregate.attachments,
                "skipped": aggregate.skipped,
            }
            source.status = "failed" if job.status == JobStatus.failed else "ready"
            source.last_synced_at = job.completed_at = __import__("datetime").datetime.now(
                __import__("datetime").UTC
            )
        except Exception as exc:
            await self.db.rollback()
            await self.db.refresh(job)
            job.status = JobStatus.failed
            job.error = f"{type(exc).__name__}: {exc}"
            job.progress = 100
            source.status = "failed"
            await self.db.commit()
            raise
        await self.db.commit()
        return aggregate

    async def _link_entities(self, owner_id: UUID, chunks: list[Chunk]) -> None:
        existing = {
            (entity.name.lower(), entity.kind): entity
            for entity in (
                await self.db.scalars(select(Entity).where(Entity.owner_id == owner_id))
            ).all()
        }
        for chunk in chunks:
            names = _entities(chunk.text)
            for name, kind in names:
                entity = existing.get((name.lower(), kind))
                if entity is None:
                    entity = Entity(owner_id=owner_id, name=name, kind=kind)
                    self.db.add(entity)
                    await self.db.flush()
                    existing[(name.lower(), kind)] = entity
            if len(names) > 1:
                for (left_name, left_kind), (right_name, right_kind) in zip(
                    names, names[1:], strict=False
                ):
                    self.db.add(
                        Relation(
                            owner_id=owner_id,
                            source_entity_id=existing[(left_name.lower(), left_kind)].id,
                            target_entity_id=existing[(right_name.lower(), right_kind)].id,
                            kind="co_occurs",
                            source_chunk_id=chunk.id,
                        )
                    )

    @staticmethod
    def _merge_result(left: ProcessingResult, right: ProcessingResult) -> ProcessingResult:
        return ProcessingResult(
            left.documents + right.documents,
            left.chunks + right.chunks,
            left.attachments + right.attachments,
            left.skipped + right.skipped,
        )
