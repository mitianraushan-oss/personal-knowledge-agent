import asyncio
import hashlib
import math
from functools import lru_cache
from typing import Protocol

from app.config import Settings, get_settings


class Embedder(Protocol):
    dimension: int

    async def embed(self, texts: list[str]) -> list[list[float]]: ...


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str, dimension: int) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError(
                "Sentence-transformer embeddings are not installed; install backend[embeddings]"
            ) from exc
        self.model = SentenceTransformer(model_name)
        self.dimension = dimension

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return (
            await asyncio.to_thread(self.model.encode, texts, normalize_embeddings=True)
        ).tolist()


class DeterministicEmbedder:
    dimension = 1024

    async def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            raw = hashlib.shake_256(text.lower().encode("utf-8")).digest(self.dimension * 4)
            vector = [
                int.from_bytes(raw[index : index + 4], "little", signed=True) / 2_147_483_648
                for index in range(0, len(raw), 4)
            ]
            norm = math.sqrt(sum(value * value for value in vector)) or 1.0
            vectors.append([value / norm for value in vector])
        return vectors


@lru_cache
def get_embedder() -> Embedder:
    settings: Settings = get_settings()
    if settings.embedding_model.lower() in {"bge", "bge-large"}:
        return SentenceTransformerEmbedder("BAAI/bge-large-en-v1.5", 1024)
    if settings.embedding_model.lower() == "bge-base":
        return SentenceTransformerEmbedder("BAAI/bge-base-en-v1.5", 768)
    if settings.embedding_model.lower() == "bge-small":
        return SentenceTransformerEmbedder("BAAI/bge-small-en-v1.5", 384)
    if settings.embedding_model.lower() in {"nomic", "nomic-embed-text"}:
        return SentenceTransformerEmbedder("nomic-ai/nomic-embed-text-v1.5", 768)
    if settings.embedding_model.lower() in {"deterministic", "fallback"}:
        return DeterministicEmbedder()
    raise RuntimeError(f"Unsupported embedding model: {settings.embedding_model}")


async def embed_texts(texts: list[str]) -> tuple[list[list[float]], str]:
    try:
        embedder = get_embedder()
        return await embedder.embed(texts), get_settings().embedding_model
    except RuntimeError:
        return await DeterministicEmbedder().embed(texts), "deterministic-fallback"
