"""Abstract base classes for storage: Logger, TaskQueue, UsageTracker."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class TaskStatus(str, Enum):
    PENDING = "pending"
    CLAIMED = "claimed"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class Task:
    id: str
    agent: str
    kind: str
    payload: dict[str, Any] = field(default_factory=dict)
    status: TaskStatus = TaskStatus.PENDING
    priority: int = 0
    created_at: datetime = field(default_factory=datetime.now)
    claimed_at: datetime | None = None
    completed_at: datetime | None = None
    result: str = ""
    retries: int = 0
    max_retries: int = 3


@dataclass
class LogEntry:
    timestamp: datetime
    agent: str
    level: str
    message: str
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class UsageRecord:
    timestamp: datetime
    agent: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    task: str = ""


class Logger(ABC):
    """Abstract logger for agent activity."""

    @abstractmethod
    async def log(self, agent: str, level: str, message: str, data: dict[str, Any] | None = None):
        ...

    @abstractmethod
    async def get_logs(self, agent: str | None = None, limit: int = 100) -> list[LogEntry]:
        ...


class TaskQueue(ABC):
    """Abstract task queue for agent work items."""

    @abstractmethod
    async def push(self, task: Task):
        ...

    @abstractmethod
    async def claim(self, agent: str) -> Task | None:
        ...

    @abstractmethod
    async def complete(self, task_id: str, result: str = ""):
        ...

    @abstractmethod
    async def fail(self, task_id: str, error: str = ""):
        ...

    @abstractmethod
    async def get_pending(self, agent: str | None = None) -> list[Task]:
        ...


class UsageTracker(ABC):
    """Abstract usage tracking for model API calls."""

    @abstractmethod
    async def record(self, agent: str, model: str, input_tokens: int, output_tokens: int, task: str = ""):
        ...

    @abstractmethod
    async def get_usage(self, agent: str | None = None, since: datetime | None = None) -> list[UsageRecord]:
        ...
