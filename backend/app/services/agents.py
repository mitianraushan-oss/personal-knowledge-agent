from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Chunk, Document, PersonalMemory
from app.services.providers import complete_with_fallback
from app.services.vectorstore import VectorHit, vector_store


@dataclass(slots=True)
class AgentState:
    owner_id: UUID
    question: str
    route: list[str] = field(default_factory=list)
    hits: list[VectorHit] = field(default_factory=list)
    answer: str = ""
    citations: list[dict[str, Any]] = field(default_factory=list)
    provider: str = "deterministic"
    provider_warning: str | None = None
    memory: list[str] = field(default_factory=list)


class KnowledgeGraph:
    async def planner(self, state: AgentState) -> AgentState:
        question = state.question.lower()
        route = ["planner", "search", "knowledge"]
        if any(word in question for word in ("report", "compare", "comprehensive", "analyze")):
            route.extend(["summary", "report"])
        elif any(word in question for word in ("summarize", "overview", "timeline", "key points")):
            route.append("summary")
        state.route = route
        return state

    async def search(self, state: AgentState) -> AgentState:
        state.hits = await vector_store.search(state.question, state.owner_id, limit=8, hybrid=True)
        return state

    async def knowledge(self, state: AgentState, db: AsyncSession) -> AgentState:
        if not state.hits:
            state.answer = "No relevant indexed knowledge was found."
            return state
        hit_ids = [UUID(hit.chunk_id) for hit in state.hits]
        rows = (
            await db.execute(
                select(Chunk, Document)
                .join(Document, Chunk.document_id == Document.id)
                .where(Chunk.id.in_(hit_ids), Document.owner_id == state.owner_id)
            )
        ).all()
        by_chunk = {str(chunk.id): (chunk, document) for chunk, document in rows}
        state.citations = []
        evidence = []
        for hit in state.hits:
            found = by_chunk.get(hit.chunk_id)
            if found is None:
                continue
            chunk, document = found
            state.citations.append(
                {
                    "document_id": document.id,
                    "chunk_id": chunk.id,
                    "title": document.title,
                    "uri": document.uri,
                    "excerpt": chunk.text[:500],
                    "score": round(hit.score, 6),
                }
            )
            evidence.append(
                f"[{len(evidence) + 1}] {chunk.text}\nSource: {document.title} ({document.uri})"
            )
        memories = (
            await db.scalars(
                select(PersonalMemory).where(PersonalMemory.owner_id == state.owner_id)
            )
        ).all()
        state.memory = [f"{item.key}: {item.value}" for item in memories[:20]]
        memory_context = "\n".join(state.memory)
        prompt = (
            f"PERSONAL MEMORY:\n{memory_context or '(none)'}\n\n"
            f"CONTEXT:\n{chr(10).join(evidence)}\nTASK: {state.question}\n"
            "Answer only from evidence and cite numbered sources as [1], [2]. "
            "State uncertainty when evidence is incomplete."
        )
        state.answer, state.provider, state.provider_warning = await complete_with_fallback(
            "You are a precise private-knowledge assistant. Never expose another user's data.",
            prompt,
        )
        return state

    async def summary(self, state: AgentState) -> AgentState:
        if "summary" in state.route and state.answer:
            lines = [line for line in state.answer.splitlines() if line.strip()]
            if len(lines) > 8:
                state.answer = "Key summary:\n" + "\n".join(lines[:8])
        return state

    async def report(self, state: AgentState) -> AgentState:
        if "report" in state.route and state.answer:
            state.answer = (
                f"Research report\n\nQuestion\n{state.question}\n\nFindings\n{state.answer}\n\n"
                f"Sources consulted\n{len(state.citations)}"
            )
        return state

    async def invoke(self, db: AsyncSession, owner_id: UUID, question: str) -> AgentState:
        state = await self.planner(AgentState(owner_id, question))
        state = await self.search(state)
        state = await self.knowledge(state, db)
        if "summary" in state.route:
            state = await self.summary(state)
        if "report" in state.route:
            state = await self.report(state)
        return state


knowledge_graph = KnowledgeGraph()
