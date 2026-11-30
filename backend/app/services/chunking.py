import re
from collections.abc import Iterator


def chunk_text(text: str, target_chars: int = 1400, overlap: int = 180) -> list[str]:
    cleaned = re.sub(r"\s+\n", "\n", text.replace("\r\n", "\n")).strip()
    if not cleaned:
        return []
    if overlap >= target_chars:
        overlap = max(0, target_chars // 5)
    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(start + target_chars, len(cleaned))
        if end < len(cleaned):
            boundary = max(
                cleaned.rfind("\n\n", start, end),
                cleaned.rfind(". ", start, end),
                cleaned.rfind("\n", start, end),
            )
            if boundary > start + target_chars // 2:
                end = boundary + 1
        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(cleaned):
            break
        start = max(start + 1, end - overlap)
    return chunks


def estimate_tokens(text: str) -> int:
    return max(1, (len(text) + 3) // 4)


def iter_chunks(text: str) -> Iterator[tuple[int, str, int]]:
    for index, chunk in enumerate(chunk_text(text)):
        yield index, chunk, estimate_tokens(chunk)
