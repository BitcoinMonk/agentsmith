"""Smallville-inspired memory stream with importance scoring."""

from __future__ import annotations

import json
import logging
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from ..adapters.base import Message, ModelAdapter

logger = logging.getLogger(__name__)


@dataclass
class MemoryEntry:
    id: str
    timestamp: float
    kind: str  # thought, observation, reflection, plan
    content: str
    importance: float = 0.0
    depth: int = 0  # 0=raw, 1=reflection, 2=meta-reflection
    references: list[str] = field(default_factory=list)
    embedding: list[float] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> MemoryEntry:
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


class MemoryStream:

    def __init__(self, path: Path | str, mission: str = ""):
        self.path = Path(path)
        self.mission = mission
        self.entries: list[MemoryEntry] = []
        self._cumulative_importance = 0.0
        self._load()

    def _load(self):
        if self.path.exists():
            for line in self.path.read_text().strip().split("\n"):
                if line.strip():
                    try:
                        self.entries.append(MemoryEntry.from_dict(json.loads(line)))
                    except (json.JSONDecodeError, TypeError) as e:
                        logger.warning("Skipping corrupt memory entry: %s", e)
            logger.info("Loaded %d memories from %s", len(self.entries), self.path)

    def _append_to_file(self, entry: MemoryEntry):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a") as f:
            f.write(json.dumps(entry.to_dict()) + "\n")

    async def add(
        self,
        content: str,
        kind: str,
        scoring_model: ModelAdapter | None = None,
        embedding_model: ModelAdapter | None = None,
        importance: float | None = None,
        depth: int = 0,
        references: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> MemoryEntry:
        if importance is None and scoring_model:
            importance = await self._score_importance(content, scoring_model)
        importance = importance or 5.0

        embedding: list[float] = []
        if embedding_model:
            embedding = await self._embed(content, embedding_model)

        entry = MemoryEntry(
            id=uuid.uuid4().hex[:16],
            timestamp=time.time(),
            kind=kind,
            content=content,
            importance=importance,
            depth=depth,
            references=references or [],
            embedding=embedding,
            metadata=metadata or {},
        )
        self.entries.append(entry)
        self._append_to_file(entry)
        self._cumulative_importance += importance
        logger.info("Memory added: [%s] importance=%.1f cumulative=%.1f", kind, importance, self._cumulative_importance)
        return entry

    async def _score_importance(self, content: str, model: ModelAdapter) -> float:
        prompt = (
            f"On a scale of 0-10, rate how important this memory is for an agent whose mission is: {self.mission}\n\n"
            f"Memory: {content}\n\n"
            "Respond with ONLY a number between 0 and 10."
        )
        try:
            resp = await model.chat(
                [Message(role="user", content=prompt)],
                temperature=0.0,
                max_tokens=16,
            )
            score = float(resp.content.strip().split()[0])
            return max(0.0, min(10.0, score))
        except (ValueError, IndexError):
            logger.warning("Failed to parse importance score, defaulting to 5.0")
            return 5.0

    async def _embed(self, text: str, model: ModelAdapter) -> list[float]:
        try:
            embeddings = await model.embed([text])
            return embeddings[0]
        except Exception as e:
            logger.warning("Embedding failed: %s", e)
            return []

    def should_reflect(self, threshold: float = 50.0) -> bool:
        return self._cumulative_importance >= threshold

    def reset_cumulative_importance(self):
        self._cumulative_importance = 0.0
