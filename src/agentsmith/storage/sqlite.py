"""SQLite storage — zero-config persistent storage for tasks, logs, and usage."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime
from typing import Any

import aiosqlite

from .base import (
    Logger, LogEntry,
    TaskQueue, Task, TaskStatus,
    UsageTracker, UsageRecord,
)

logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    agent TEXT NOT NULL,
    kind TEXT NOT NULL,
    payload TEXT DEFAULT '{}',
    status TEXT DEFAULT 'pending',
    priority INTEGER DEFAULT 0,
    created_at TEXT NOT NULL,
    claimed_at TEXT,
    completed_at TEXT,
    result TEXT DEFAULT '',
    retries INTEGER DEFAULT 0,
    max_retries INTEGER DEFAULT 3
);

CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    agent TEXT NOT NULL,
    level TEXT NOT NULL,
    message TEXT NOT NULL,
    data TEXT DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    agent TEXT NOT NULL,
    model TEXT NOT NULL,
    input_tokens INTEGER DEFAULT 0,
    output_tokens INTEGER DEFAULT 0,
    task TEXT DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
CREATE INDEX IF NOT EXISTS idx_tasks_agent ON tasks(agent);
CREATE INDEX IF NOT EXISTS idx_logs_agent ON logs(agent);
CREATE INDEX IF NOT EXISTS idx_usage_agent ON usage(agent);
"""


class SQLiteStorage(Logger, TaskQueue, UsageTracker):
    """Unified SQLite storage implementing all three ABCs."""

    def __init__(self, db_path: str = "agentsmith.db"):
        self.db_path = db_path
        self._initialized = False

    async def _ensure_init(self):
        if self._initialized:
            return
        async with aiosqlite.connect(self.db_path) as db:
            await db.executescript(SCHEMA)
            await db.commit()
        self._initialized = True

    async def _connect(self) -> aiosqlite.Connection:
        await self._ensure_init()
        return await aiosqlite.connect(self.db_path)

    # --- Logger ---

    async def log(self, agent: str, level: str, message: str, data: dict[str, Any] | None = None):
        async with await self._connect() as db:
            await db.execute(
                "INSERT INTO logs (timestamp, agent, level, message, data) VALUES (?, ?, ?, ?, ?)",
                (datetime.now().isoformat(), agent, level, message, json.dumps(data or {})),
            )
            await db.commit()

    async def get_logs(self, agent: str | None = None, limit: int = 100) -> list[LogEntry]:
        async with await self._connect() as db:
            if agent:
                cursor = await db.execute(
                    "SELECT timestamp, agent, level, message, data FROM logs WHERE agent = ? ORDER BY id DESC LIMIT ?",
                    (agent, limit),
                )
            else:
                cursor = await db.execute(
                    "SELECT timestamp, agent, level, message, data FROM logs ORDER BY id DESC LIMIT ?",
                    (limit,),
                )
            rows = await cursor.fetchall()
            return [
                LogEntry(
                    timestamp=datetime.fromisoformat(r[0]),
                    agent=r[1],
                    level=r[2],
                    message=r[3],
                    data=json.loads(r[4]),
                )
                for r in reversed(rows)
            ]

    # --- TaskQueue ---

    async def push(self, task: Task):
        if not task.id:
            task.id = uuid.uuid4().hex[:16]
        async with await self._connect() as db:
            await db.execute(
                """INSERT INTO tasks (id, agent, kind, payload, status, priority, created_at, max_retries)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (task.id, task.agent, task.kind, json.dumps(task.payload),
                 task.status.value, task.priority, task.created_at.isoformat(), task.max_retries),
            )
            await db.commit()

    async def claim(self, agent: str) -> Task | None:
        async with await self._connect() as db:
            cursor = await db.execute(
                """SELECT id, agent, kind, payload, status, priority, created_at, max_retries, retries
                   FROM tasks WHERE status = 'pending' AND agent = ?
                   ORDER BY priority DESC, created_at ASC LIMIT 1""",
                (agent,),
            )
            row = await cursor.fetchone()
            if not row:
                return None
            now = datetime.now().isoformat()
            await db.execute(
                "UPDATE tasks SET status = 'claimed', claimed_at = ? WHERE id = ?",
                (now, row[0]),
            )
            await db.commit()
            return Task(
                id=row[0], agent=row[1], kind=row[2],
                payload=json.loads(row[3]), status=TaskStatus.CLAIMED,
                priority=row[5], created_at=datetime.fromisoformat(row[6]),
                claimed_at=datetime.fromisoformat(now),
                max_retries=row[7], retries=row[8],
            )

    async def complete(self, task_id: str, result: str = ""):
        async with await self._connect() as db:
            await db.execute(
                "UPDATE tasks SET status = 'completed', completed_at = ?, result = ? WHERE id = ?",
                (datetime.now().isoformat(), result, task_id),
            )
            await db.commit()

    async def fail(self, task_id: str, error: str = ""):
        async with await self._connect() as db:
            cursor = await db.execute(
                "SELECT retries, max_retries FROM tasks WHERE id = ?", (task_id,),
            )
            row = await cursor.fetchone()
            if row and row[0] < row[1]:
                await db.execute(
                    "UPDATE tasks SET status = 'pending', retries = retries + 1, result = ? WHERE id = ?",
                    (error, task_id),
                )
            else:
                await db.execute(
                    "UPDATE tasks SET status = 'failed', completed_at = ?, result = ? WHERE id = ?",
                    (datetime.now().isoformat(), error, task_id),
                )
            await db.commit()

    async def get_pending(self, agent: str | None = None) -> list[Task]:
        async with await self._connect() as db:
            if agent:
                cursor = await db.execute(
                    "SELECT id, agent, kind, payload, status, priority, created_at, max_retries, retries FROM tasks WHERE status = 'pending' AND agent = ? ORDER BY priority DESC",
                    (agent,),
                )
            else:
                cursor = await db.execute(
                    "SELECT id, agent, kind, payload, status, priority, created_at, max_retries, retries FROM tasks WHERE status = 'pending' ORDER BY priority DESC",
                )
            rows = await cursor.fetchall()
            return [
                Task(
                    id=r[0], agent=r[1], kind=r[2],
                    payload=json.loads(r[3]), status=TaskStatus(r[4]),
                    priority=r[5], created_at=datetime.fromisoformat(r[6]),
                    max_retries=r[7], retries=r[8],
                )
                for r in rows
            ]

    # --- UsageTracker ---

    async def record(self, agent: str, model: str, input_tokens: int, output_tokens: int, task: str = ""):
        async with await self._connect() as db:
            await db.execute(
                "INSERT INTO usage (timestamp, agent, model, input_tokens, output_tokens, task) VALUES (?, ?, ?, ?, ?, ?)",
                (datetime.now().isoformat(), agent, model, input_tokens, output_tokens, task),
            )
            await db.commit()

    async def get_usage(self, agent: str | None = None, since: datetime | None = None) -> list[UsageRecord]:
        async with await self._connect() as db:
            query = "SELECT timestamp, agent, model, input_tokens, output_tokens, task FROM usage"
            params: list[Any] = []
            conditions = []
            if agent:
                conditions.append("agent = ?")
                params.append(agent)
            if since:
                conditions.append("timestamp >= ?")
                params.append(since.isoformat())
            if conditions:
                query += " WHERE " + " AND ".join(conditions)
            query += " ORDER BY id DESC"
            cursor = await db.execute(query, params)
            rows = await cursor.fetchall()
            return [
                UsageRecord(
                    timestamp=datetime.fromisoformat(r[0]),
                    agent=r[1], model=r[2],
                    input_tokens=r[3], output_tokens=r[4], task=r[5],
                )
                for r in reversed(rows)
            ]
