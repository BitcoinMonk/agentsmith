"""Slack gateway — using slack-bolt in socket mode."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from .base import Gateway, IncomingMessage, OutgoingMessage, MessageHandler

logger = logging.getLogger(__name__)


class SlackGateway(Gateway):

    def __init__(self, bot_token: str, app_token: str, channel: str = ""):
        self.bot_token = bot_token
        self.app_token = app_token
        self.default_channel = channel
        self._handler: MessageHandler | None = None
        self._app = None
        self._socket_handler = None

    async def start(self, handler: MessageHandler):
        from slack_bolt.async_app import AsyncApp
        from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler

        self._handler = handler
        self._app = AsyncApp(token=self.bot_token)

        @self._app.event("message")
        async def handle_message(event: dict, say: Any):
            text = event.get("text", "")
            if not text:
                return
            incoming = IncomingMessage(
                text=text,
                sender=event.get("user", ""),
                channel=event.get("channel", ""),
                metadata={"ts": event.get("ts", "")},
            )
            response = await handler(incoming)
            if response:
                await say(response)

        self._socket_handler = AsyncSocketModeHandler(self._app, self.app_token)
        logger.info("Slack gateway starting (socket mode)")
        await self._socket_handler.start_async()

    async def stop(self):
        if self._socket_handler:
            await self._socket_handler.close_async()
            logger.info("Slack gateway stopped")

    async def send(self, message: OutgoingMessage) -> bool:
        if not self._app:
            logger.warning("Slack gateway not started, cannot send")
            return False
        try:
            channel = message.channel or self.default_channel
            if not channel:
                logger.warning("No channel specified for Slack message")
                return False
            await self._app.client.chat_postMessage(
                channel=channel,
                text=message.text,
                thread_ts=message.reply_to or None,
            )
            return True
        except Exception as e:
            logger.error("Slack send error: %s", e)
            return False
