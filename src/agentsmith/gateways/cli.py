"""CLI REPL gateway — interactive terminal interface."""

from __future__ import annotations

import asyncio
import logging
import sys

from .base import Gateway, IncomingMessage, OutgoingMessage, MessageHandler

logger = logging.getLogger(__name__)


class CLIGateway(Gateway):

    def __init__(self, prompt: str = "> ", agent_name: str = "agent"):
        self.prompt = prompt
        self.agent_name = agent_name
        self._running = False

    async def start(self, handler: MessageHandler):
        self._running = True
        print(f"[{self.agent_name}] CLI gateway started. Type 'quit' or 'exit' to stop.")
        while self._running:
            try:
                line = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: input(self.prompt)
                )
                line = line.strip()
                if not line:
                    continue
                if line.lower() in ("quit", "exit"):
                    self._running = False
                    break

                incoming = IncomingMessage(
                    text=line,
                    sender="user",
                    channel="cli",
                )
                response = await handler(incoming)
                if response:
                    await self.send(OutgoingMessage(text=response, channel="cli"))

            except (EOFError, KeyboardInterrupt):
                self._running = False
                print()
                break

    async def stop(self):
        self._running = False

    async def send(self, message: OutgoingMessage) -> bool:
        print(f"\n[{self.agent_name}] {message.text}\n")
        return True
