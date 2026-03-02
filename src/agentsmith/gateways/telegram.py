"""Telegram gateway — Bot API for sending and receiving messages."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

from .base import Gateway, IncomingMessage, OutgoingMessage, MessageHandler

logger = logging.getLogger(__name__)


class TelegramGateway(Gateway):

    def __init__(self, bot_token: str, chat_id: str, poll_interval: float = 2.0):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.poll_interval = poll_interval
        self._base_url = f"https://api.telegram.org/bot{bot_token}"
        self._running = False
        self._offset = 0

    async def start(self, handler: MessageHandler):
        self._running = True
        logger.info("Telegram gateway started (chat_id=%s)", self.chat_id)
        while self._running:
            try:
                updates = await self._get_updates()
                for update in updates:
                    msg = update.get("message", {})
                    text = msg.get("text", "")
                    if not text:
                        continue
                    sender = msg.get("from", {}).get("username", "unknown")
                    incoming = IncomingMessage(
                        text=text,
                        sender=sender,
                        channel=str(msg.get("chat", {}).get("id", "")),
                        metadata={"update_id": update.get("update_id")},
                    )
                    response = await handler(incoming)
                    if response:
                        await self.send(OutgoingMessage(text=response, channel=self.chat_id))
            except Exception as e:
                logger.error("Telegram poll error: %s", e)
            await asyncio.sleep(self.poll_interval)

    async def stop(self):
        self._running = False

    async def send(self, message: OutgoingMessage) -> bool:
        text = message.text
        if len(text) > 4096:
            text = text[:4090] + "\n..."
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.post(
                    f"{self._base_url}/sendMessage",
                    json={
                        "chat_id": message.channel or self.chat_id,
                        "text": text,
                        "parse_mode": "Markdown",
                    },
                )
                if resp.status_code == 200:
                    logger.info("Telegram message sent (%d chars)", len(text))
                    return True
                else:
                    logger.warning("Telegram send failed: %s %s", resp.status_code, resp.text)
                    return False
        except Exception as e:
            logger.error("Telegram error: %s", e)
            return False

    async def _get_updates(self) -> list[dict[str, Any]]:
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.get(
                    f"{self._base_url}/getUpdates",
                    params={"offset": self._offset, "timeout": 20},
                )
                if resp.status_code != 200:
                    return []
                data = resp.json()
                updates = data.get("result", [])
                if updates:
                    self._offset = updates[-1]["update_id"] + 1
                return updates
        except Exception as e:
            logger.error("Telegram getUpdates error: %s", e)
            return []
