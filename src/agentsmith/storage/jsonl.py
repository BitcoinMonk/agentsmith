"""JSONL file-based storage — simple, inspectable, zero-dependency."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from .base import Logger, LogEntry

logger = logging.getLogger(__name__)


class JSONLLogger(Logger):
    """Append-only JSONL logger."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    async def log(self, agent: str, level: str, message: str, data: dict[str, Any] | None = None):
        entry = {
            "timestamp": datetime.now().isoformat(),
            "agent": agent,
            "level": level,
            "message": message,
        }
        if data:
            entry["data"] = data
        with open(self.path, "a") as f:
            f.write(json.dumps(entry) + "\n")

    async def get_logs(self, agent: str | None = None, limit: int = 100) -> list[LogEntry]:
        if not self.path.exists():
            return []
        entries = []
        for line in self.path.read_text().strip().split("\n"):
            if not line.strip():
                continue
            try:
                d = json.loads(line)
                if agent and d.get("agent") != agent:
                    continue
                entries.append(LogEntry(
                    timestamp=datetime.fromisoformat(d["timestamp"]),
                    agent=d["agent"],
                    level=d["level"],
                    message=d["message"],
                    data=d.get("data", {}),
                ))
            except (json.JSONDecodeError, KeyError):
                continue
        return entries[-limit:]
