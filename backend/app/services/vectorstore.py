import logging
import math
import re
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from app.config import get_settings
from app.services.embeddings import embed_texts

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class VectorHit:
    chunk_id: str
    score: float
    text: str
    document_id: str
    owner_id: str
    payload: dict[str, Any]


class HybridVectorStore:
    """Qdrant-backed dense retrieval with owner-filtered lexical re-ranking."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._client: Any | None = None
        self._memory: dict[str, dict[str, Any]] = {}

    def _get_client(self) -> Any | None:
        if not self.settings.qdrant_url:
            return None
        if self._client is not None:
            return self._client
        try:
            from qdrant_client import QdrantClient

            client = QdrantClient(
                url=self.settings.qdrant_url,
                api_key=self.settings.qdrant_api_key or None,
                timeout=2,
            )
            client.get_collections()
            self._client = client
            return client
        except Exception as exc:
            logger.warning("Qdrant unavailable; using in-process retrieval: %s", exc)
            return None

    @staticmethod
    def _lexical_score(query: str, text: str) -> float:
        tokens = re.findall(r"\w+", query.lower())
        if not tokens:
            return 0.0
        haystack = re.findall(r"\w+", text.lower())
        return sum(min(haystack.count(token), 3) for token in tokens) / (
            len(tokens) + len(haystack) * 0.01
        )

    @staticmethod
    def _cosine(left: list[float], right: list[float]) -> float:
        dot = sum(a * b for a, b in zip(left, right, strict=True))
        lnorm = math.sqrt(sum(value * value for value in left))
        rnorm = math.sqrt(sum(value * value for value in right))
        return dot / (lnorm * rnorm or 1.0)

    async def upsert(
        self,
        chunk_id: UUID,
        text: str,
        document_id: UUID,
        owner_id: UUID,
        payload: dict[str, Any] | None = None,
    ) -> str:
        vectors, _ = await embed_texts([text])
        vector = vectors[0]
        point_payload = {
            "text": text,
            "document_id": str(document_id),
            "owner_id": str(owner_id),
            **(payload or {}),
        }
        point_id = str(chunk_id)
        self._memory[point_id] = {"vector": vector, **point_payload}
        client = self._get_client()
        if client:
            try:
                from qdrant_client.models import Distance, PointStruct, VectorParams

                collections = {item.name for item in client.get_collections().collections}
                if self.settings.qdrant_collection not in collections:
                    client.create_collection(
                        self.settings.qdrant_collection,
                        vectors_config=VectorParams(size=len(vector), distance=Distance.COSINE),
                    )
                client.upsert(
                    collection_name=self.settings.qdrant_collection,
                    points=[PointStruct(id=point_id, vector=vector, payload=point_payload)],
                    wait=True,
                )
            except Exception:
                logger.exception("Qdrant upsert failed; point retained in process memory")
        return point_id

    async def delete_document(self, document_id: UUID) -> int:
        point_ids = [
            point_id
            for point_id, point in self._memory.items()
            if point["document_id"] == str(document_id)
        ]
        for point_id in point_ids:
            self._memory.pop(point_id, None)
        client = self._get_client()
        if client:
            try:
                from qdrant_client.models import FieldCondition, Filter, MatchValue

                client.delete(
                    collection_name=self.settings.qdrant_collection,
                    points_selector=Filter(
                        must=[
                            FieldCondition(
                                key="document_id", match=MatchValue(value=str(document_id))
                            )
                        ]
                    ),
                    wait=True,
                )
            except Exception:
                logger.exception("Qdrant document deletion failed")
        return len(point_ids)

    async def search(
        self, query: str, owner_id: UUID, limit: int = 10, hybrid: bool = True
    ) -> list[VectorHit]:
        vectors, _ = await embed_texts([query])
        query_vector = vectors[0]
        candidates: dict[str, VectorHit] = {}
        client = self._get_client()
        if client:
            try:
                from qdrant_client.models import FieldCondition, Filter, MatchValue

                query_filter = Filter(
                    must=[FieldCondition(key="owner_id", match=MatchValue(value=str(owner_id)))]
                )
                if hasattr(client, "query_points"):
                    found = client.query_points(
                        collection_name=self.settings.qdrant_collection,
                        query=query_vector,
                        query_filter=query_filter,
                        limit=min(50, limit * 5),
                        with_payload=True,
                    ).points
                else:
                    found = client.search(
                        collection_name=self.settings.qdrant_collection,
                        query_vector=query_vector,
                        query_filter=query_filter,
                        limit=min(50, limit * 5),
                        with_payload=True,
                    )
                for item in found:
                    payload = item.payload or {}
                    candidates[str(item.id)] = VectorHit(
                        chunk_id=str(item.id),
                        score=float(item.score),
                        text=str(payload.get("text", "")),
                        document_id=str(payload.get("document_id", "")),
                        owner_id=str(payload.get("owner_id", "")),
                        payload=payload,
                    )
            except Exception:
                logger.exception("Qdrant search failed; using process-memory points")
        for point_id, point in self._memory.items():
            if point["owner_id"] != str(owner_id):
                continue
            candidates[point_id] = VectorHit(
                chunk_id=point_id,
                score=self._cosine(query_vector, point["vector"]),
                text=point["text"],
                document_id=point["document_id"],
                owner_id=point["owner_id"],
                payload={key: value for key, value in point.items() if key != "vector"},
            )
        hits = list(candidates.values())
        if hybrid:
            for hit in hits:
                hit.score = hit.score * 0.75 + self._lexical_score(query, hit.text) * 0.25
        return sorted(hits, key=lambda item: item.score, reverse=True)[:limit]

    async def warm_from_database(self, db: Any) -> int:
        """Rebuild the in-process index from stored chunks when Qdrant is unavailable.

        Without Qdrant, vectors live only in process memory and would otherwise be lost on
        every restart, leaving previously ingested documents unsearchable.
        """
        if self._get_client() is not None:
            return 0
        from sqlalchemy import select

        from app.models import Chunk, Document

        rows = (
            await db.execute(
                select(Chunk, Document).join(Document, Chunk.document_id == Document.id)
            )
        ).all()
        pending = [
            (chunk, document) for chunk, document in rows if str(chunk.id) not in self._memory
        ]
        batch_size = 64
        for start in range(0, len(pending), batch_size):
            batch = pending[start : start + batch_size]
            vectors, _ = await embed_texts([chunk.text for chunk, _ in batch])
            for (chunk, document), vector in zip(batch, vectors, strict=True):
                self._memory[str(chunk.id)] = {
                    "vector": vector,
                    "text": chunk.text,
                    "document_id": str(document.id),
                    "owner_id": str(document.owner_id),
                    "title": document.title,
                    "uri": document.uri,
                    "mime_type": document.mime_type,
                    "chunk_index": chunk.chunk_index,
                }
        return len(pending)

    def status(self) -> dict[str, Any]:
        return {
            "backend": "qdrant" if self._get_client() else "in-process-fallback",
            "url": self.settings.qdrant_url,
            "collection": self.settings.qdrant_collection,
            "memory_points": len(self._memory),
        }


vector_store = HybridVectorStore()
