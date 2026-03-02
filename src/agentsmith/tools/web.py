"""Web tool — search the web or fetch a URL."""

from __future__ import annotations

import html
import logging
import re

import httpx

from .registry import ToolDef

logger = logging.getLogger(__name__)

MAX_CONTENT = 12_000


def html_to_text(raw: str) -> str:
    text = re.sub(r"<script[^>]*>.*?</script>", "", raw, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


async def fetch_url(url: str) -> str:
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=30) as client:
            resp = await client.get(url, headers={"User-Agent": "AgentSmith/1.0"})
            resp.raise_for_status()
            content_type = resp.headers.get("content-type", "")
            if "html" in content_type:
                text = html_to_text(resp.text)
            else:
                text = resp.text
            if len(text) > MAX_CONTENT:
                text = text[:MAX_CONTENT] + f"\n... (truncated, {len(text)} total chars)"
            return text
    except Exception as e:
        return f"Fetch error: {e}"


async def search_web(query: str, max_results: int = 5) -> str:
    try:
        try:
            from ddgs import DDGS
        except ImportError:
            from duckduckgo_search import DDGS

        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=max_results))

        if not results:
            return f"No results found for: {query}"

        parts = []
        for r in results:
            title = r.get("title", "")
            url = r.get("href", "")
            snippet = r.get("body", "")
            parts.append(f"**{title}**\n{url}\n{snippet}")

        return "\n\n".join(parts)

    except Exception as e:
        return f"Web search error: {e}"


async def web(action: str, query: str = "", url: str = "") -> str:
    if action == "search":
        if not query:
            return "Error: 'query' is required for search"
        return await search_web(query)
    elif action == "fetch":
        if not url:
            return "Error: 'url' is required for fetch"
        return await fetch_url(url)
    else:
        return f"Unknown action '{action}'. Use 'search' or 'fetch'."


def make_web_tool() -> ToolDef:
    return ToolDef(
        name="web",
        description="Search the web or fetch a URL. Use action='search' with a query, or action='fetch' with a url.",
        parameters={
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["search", "fetch"], "description": "search or fetch"},
                "query": {"type": "string", "description": "Search query (for action=search)"},
                "url": {"type": "string", "description": "URL to fetch (for action=fetch)"},
            },
            "required": ["action"],
        },
        func=web,
    )
