"""Agent base class — the think cycle without personality."""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from .adapters.base import Message, ModelResponse
from .router import ModelRouter
from .tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 15


@dataclass
class AgentConfig:
    name: str
    system_prompt: str
    model_overrides: dict[str, str] = field(default_factory=dict)
    max_tool_rounds: int = MAX_TOOL_ROUNDS
    temperature: float = 0.7
    max_tokens: int = 4096


class Agent:
    """Generic agent: system prompt + router + tools + think loop."""

    def __init__(
        self,
        config: AgentConfig,
        router: ModelRouter,
        registry: ToolRegistry,
    ):
        self.config = config
        self.router = router
        self.registry = registry
        self._cycle_count = 0

    def _get_model(self, task: str):
        return self.router.get(task, self.config.model_overrides)

    async def think(self, user_message: str) -> str:
        """Run one think cycle: system prompt + user message -> tool loop -> final response."""
        self._cycle_count += 1
        messages = [
            Message(role="system", content=self.config.system_prompt),
            Message(role="user", content=user_message),
        ]
        return await self._tool_loop(messages)

    async def chat(self, messages: list[Message]) -> str:
        """Run a think cycle with a full message history."""
        self._cycle_count += 1
        return await self._tool_loop(messages)

    async def _tool_loop(self, messages: list[Message]) -> str:
        """Execute the LLM tool loop until done or max rounds reached."""
        thinking_model = self._get_model("thinking")
        tools = self.registry.get_definitions() or None

        final_content = ""
        for round_num in range(self.config.max_tool_rounds):
            resp: ModelResponse = await thinking_model.chat(
                messages,
                tools=tools,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
            )

            if resp.content:
                final_content = resp.content

            if not resp.has_tool_calls:
                break

            # Add assistant message with tool calls
            messages.append(Message(
                role="assistant",
                content=resp.content,
                tool_calls=resp.tool_calls,
            ))

            # Execute tools and add results
            for tc in resp.tool_calls:
                logger.info("Tool call: %s(%s)", tc.name, list(tc.arguments.keys()))
                result = await self.registry.execute(tc.name, tc.arguments)
                messages.append(Message(
                    role="tool",
                    content=result,
                    tool_call_id=tc.id,
                    name=tc.name,
                ))

        return final_content

    async def cycle(self, user_message: str = "Continue your work.") -> str:
        """Run one full cycle. Override in subclasses for custom behavior."""
        try:
            return await self.think(user_message)
        except Exception as e:
            logger.error("[%s] Error in cycle %d: %s", self.config.name, self._cycle_count, e, exc_info=True)
            return f"Error: {e}"
