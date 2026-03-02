"""Three-factor memory retrieval: recency + importance + relevance."""

from __future__ import annotations

import math
import time

from .stream import MemoryEntry


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    mag_a = math.sqrt(sum(x * x for x in a))
    mag_b = math.sqrt(sum(x * x for x in b))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)


def retrieve(
    query_embedding: list[float],
    entries: list[MemoryEntry],
    top_k: int = 5,
    now: float | None = None,
    recency_weight: float = 1.0,
    importance_weight: float = 1.0,
    relevance_weight: float = 1.0,
    decay_rate: float = 0.995,
) -> list[MemoryEntry]:
    if not entries:
        return []

    now = now or time.time()
    scored: list[tuple[float, MemoryEntry]] = []

    max_importance = max((e.importance for e in entries), default=1.0) or 1.0

    for entry in entries:
        hours_ago = (now - entry.timestamp) / 3600.0
        recency = decay_rate ** hours_ago

        importance = entry.importance / max_importance

        relevance = cosine_similarity(query_embedding, entry.embedding)

        score = (
            recency_weight * recency
            + importance_weight * importance
            + relevance_weight * relevance
        )
        scored.append((score, entry))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [entry for _, entry in scored[:top_k]]
