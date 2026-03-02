"""Gateway ABC and message types."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Awaitable


@dataclass
class IncomingMessage:
    text: str
    sender: str = ""
    channel: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class OutgoingMessage:
    text: str
    channel: str = ""
    reply_to: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


MessageHandler = Callable[[IncomingMessage], Awaitable[str]]


class Gateway(ABC):
    """Abstract base for message gateways (Telegram, Slack, CLI, etc.)."""

    @abstractmethod
    async def start(self, handler: MessageHandler):
        """Start listening for messages. Calls handler for each incoming message."""
        ...

    @abstractmethod
    async def stop(self):
        """Stop the gateway."""
        ...

    @abstractmethod
    async def send(self, message: OutgoingMessage) -> bool:
        """Send a message through the gateway."""
        ...
