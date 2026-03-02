"""Health check framework — register checks, run them, report status."""

from __future__ import annotations

import asyncio
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Awaitable

logger = logging.getLogger(__name__)


class CheckStatus(Enum):
    OK = "ok"
    WARN = "warn"
    FAIL = "fail"


@dataclass
class CheckResult:
    name: str
    status: CheckStatus
    message: str = ""
    duration_ms: float = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.status == CheckStatus.OK


class HealthCheck(ABC):
    """Abstract base for a single health check."""

    name: str = "unnamed"

    @abstractmethod
    async def check(self) -> CheckResult:
        ...


class FunctionCheck(HealthCheck):
    """Health check wrapping an async callable."""

    def __init__(self, name: str, func: Callable[[], Awaitable[CheckResult]]):
        self.name = name
        self._func = func

    async def check(self) -> CheckResult:
        return await self._func()


class HealthCheckRunner:
    """Runs a set of health checks and collects results."""

    def __init__(self):
        self._checks: list[HealthCheck] = []

    def register(self, check: HealthCheck):
        self._checks.append(check)

    def register_func(
        self, name: str, func: Callable[[], Awaitable[CheckResult]]
    ):
        self._checks.append(FunctionCheck(name, func))

    async def run_all(self) -> list[CheckResult]:
        results = []
        for check in self._checks:
            start = time.monotonic()
            try:
                result = await check.check()
                result.duration_ms = (time.monotonic() - start) * 1000
            except Exception as e:
                result = CheckResult(
                    name=check.name,
                    status=CheckStatus.FAIL,
                    message=f"Exception: {e}",
                    duration_ms=(time.monotonic() - start) * 1000,
                )
            results.append(result)
        return results

    async def run_all_parallel(self) -> list[CheckResult]:
        async def _run_one(check: HealthCheck) -> CheckResult:
            start = time.monotonic()
            try:
                result = await check.check()
                result.duration_ms = (time.monotonic() - start) * 1000
                return result
            except Exception as e:
                return CheckResult(
                    name=check.name,
                    status=CheckStatus.FAIL,
                    message=f"Exception: {e}",
                    duration_ms=(time.monotonic() - start) * 1000,
                )

        return await asyncio.gather(*[_run_one(c) for c in self._checks])

    def summary(self, results: list[CheckResult]) -> str:
        lines = []
        for r in results:
            icon = {"ok": "+", "warn": "~", "fail": "!"}[r.status.value]
            line = f"[{icon}] {r.name}: {r.status.value}"
            if r.message:
                line += f" — {r.message}"
            line += f" ({r.duration_ms:.0f}ms)"
            lines.append(line)
        return "\n".join(lines)
