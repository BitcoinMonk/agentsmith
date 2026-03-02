"""MCP server client — discover and register tools from MCP servers."""

from __future__ import annotations

import logging
import os
from typing import Any

from mcp import ClientSession
from mcp.client.sse import sse_client
from mcp.client.streamable_http import streamablehttp_client

from .registry import ToolDef, ToolRegistry

logger = logging.getLogger(__name__)


def _resolve_env(val: str) -> str:
    if isinstance(val, str) and val.startswith("${") and val.endswith("}"):
        return os.environ.get(val[2:-1], "")
    return val


class MCPClient:

    WRITE_TOOLS = frozenset({
        "create-note", "delete-note", "search-replace-note", "sync-todo-index",
    })

    def __init__(self, name: str, server_config: dict):
        self.name = name
        self.base_url = server_config["url"].rstrip("/")
        self.transport = server_config.get("transport", "sse")
        self.endpoint = server_config.get("endpoint", "/sse" if self.transport == "sse" else "/mcp")
        self.token = _resolve_env(server_config.get("token", ""))
        self.read_only = server_config.get("read_only", False)

    def _url(self) -> str:
        return f"{self.base_url}{self.endpoint}"

    def _headers(self) -> dict[str, str]:
        headers = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    async def discover_and_register(self, registry: ToolRegistry):
        try:
            tools = await self._list_tools()
            for tool in tools:
                if self.read_only and tool.name in self.WRITE_TOOLS:
                    logger.info("Skipping write tool (read_only): %s/%s", self.name, tool.name)
                    continue
                prefixed_name = f"mcp_{self.name}_{tool.name}"
                registry.register(ToolDef(
                    name=prefixed_name,
                    description=tool.description or "",
                    parameters=tool.inputSchema if tool.inputSchema else {"type": "object", "properties": {}},
                    func=self._make_caller(tool.name),
                ))
                logger.info("Registered MCP tool: %s", prefixed_name)
        except Exception as e:
            logger.warning("Failed to discover tools from MCP server '%s' at %s: %s", self.name, self._url(), e)

    async def _list_tools(self):
        if self.transport == "sse":
            async with sse_client(self._url(), headers=self._headers()) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.list_tools()
                    return result.tools
        else:
            async with streamablehttp_client(self._url(), headers=self._headers()) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.list_tools()
                    return result.tools

    def _make_caller(self, tool_name: str):
        async def call_tool(**kwargs: Any) -> str:
            try:
                if self.transport == "sse":
                    async with sse_client(self._url(), headers=self._headers()) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            result = await session.call_tool(tool_name, kwargs)
                else:
                    async with streamablehttp_client(self._url(), headers=self._headers()) as (read, write, _):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            result = await session.call_tool(tool_name, kwargs)

                parts = []
                for block in result.content:
                    if hasattr(block, "text"):
                        parts.append(block.text)
                    else:
                        parts.append(str(block))
                return "\n".join(parts) if parts else str(result)

            except Exception as e:
                return f"MCP tool error ({tool_name}): {e}"

        return call_tool
