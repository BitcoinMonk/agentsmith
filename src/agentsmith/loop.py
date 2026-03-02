"""Loop runners — continuous, cron, and one-shot execution strategies.

Each runner takes an agent and drives its cycle() method with a different
scheduling strategy. The agent itself doesn't know how it's being run.
"""

from __future__ import annotations

import asyncio
import logging
import signal
import time
from abc import ABC, abstractmethod
from typing import Any

from .agent import Agent

logger = logging.getLogger(__name__)


class LoopRunner(ABC):
    """Abstract base for loop execution strategies."""

    @abstractmethod
    async def run(self, agent: Agent, **kwargs: Any):
        ...

    @abstractmethod
    async def stop(self):
        ...


class ContinuousLoop(LoopRunner):
    """Runs agent.cycle() in a loop with a fixed interval between cycles."""

    def __init__(self, interval: float = 60.0):
        self.interval = interval
        self._running = False

    async def run(self, agent: Agent, **kwargs: Any):
        self._running = True
        user_message = kwargs.get("message", "Continue your work.")
        logger.info(
            "ContinuousLoop started for '%s' (interval=%.0fs)",
            agent.config.name, self.interval,
        )

        while self._running:
            start = time.monotonic()
            try:
                await agent.cycle(user_message)
            except Exception as e:
                logger.error("Cycle error: %s", e, exc_info=True)

            elapsed = time.monotonic() - start
            sleep_time = max(0, self.interval - elapsed)
            if sleep_time > 0 and self._running:
                await asyncio.sleep(sleep_time)

    async def stop(self):
        self._running = False


class CronLoop(LoopRunner):
    """Runs agent.cycle() at specific times using a simple schedule.

    Schedule format: list of "HH:MM" strings (24h). Checks every 30s
    and fires if within the check window.
    """

    def __init__(self, schedule: list[str], timezone_offset: int = 0):
        self.schedule = schedule  # ["09:00", "15:00", "21:00"]
        self.timezone_offset = timezone_offset
        self._running = False
        self._last_fired: str = ""

    async def run(self, agent: Agent, **kwargs: Any):
        self._running = True
        user_message = kwargs.get("message", "Continue your work.")
        logger.info(
            "CronLoop started for '%s' (schedule=%s)",
            agent.config.name, self.schedule,
        )

        while self._running:
            now = time.time() + self.timezone_offset * 3600
            current_time = time.strftime("%H:%M", time.gmtime(now))

            if current_time in self.schedule and current_time != self._last_fired:
                self._last_fired = current_time
                logger.info("Cron trigger at %s", current_time)
                try:
                    await agent.cycle(user_message)
                except Exception as e:
                    logger.error("Cycle error: %s", e, exc_info=True)

            await asyncio.sleep(30)

    async def stop(self):
        self._running = False


class OneShotLoop(LoopRunner):
    """Runs agent.cycle() exactly once and returns."""

    async def run(self, agent: Agent, **kwargs: Any) -> str:
        user_message = kwargs.get("message", "Continue your work.")
        logger.info("OneShotLoop running for '%s'", agent.config.name)
        return await agent.cycle(user_message)

    async def stop(self):
        pass  # Nothing to stop


async def run_agent(
    agent: Agent,
    mode: str = "continuous",
    interval: float = 60.0,
    schedule: list[str] | None = None,
    message: str = "Continue your work.",
    handle_signals: bool = True,
) -> str | None:
    """Convenience function to run an agent with a loop strategy.

    Args:
        agent: The agent to run.
        mode: "continuous", "cron", or "oneshot".
        interval: Seconds between cycles (continuous mode).
        schedule: List of "HH:MM" times (cron mode).
        message: User message passed to each cycle.
        handle_signals: Register SIGINT/SIGTERM handlers for graceful shutdown.

    Returns:
        The cycle result for oneshot mode, None otherwise.
    """
    if mode == "oneshot":
        runner = OneShotLoop()
        return await runner.run(agent, message=message)

    if mode == "cron":
        if not schedule:
            raise ValueError("CronLoop requires a schedule (list of 'HH:MM' strings)")
        runner = CronLoop(schedule)
    else:
        runner = ContinuousLoop(interval)

    if handle_signals:
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, lambda: asyncio.create_task(runner.stop()))

    await runner.run(agent, message=message)
    return None
