"""Reflection synthesis — triggered when cumulative importance crosses threshold."""

from __future__ import annotations

import logging

from ..adapters.base import Message, ModelAdapter
from .stream import MemoryEntry, MemoryStream

logger = logging.getLogger(__name__)


async def reflect(
    memory: MemoryStream,
    thinking_model: ModelAdapter,
    scoring_model: ModelAdapter | None = None,
    embedding_model: ModelAdapter | None = None,
    recent_count: int = 15,
) -> MemoryEntry | None:
    """Synthesize reflections from recent memories.

    Resets cumulative importance after reflecting.
    """
    recent = memory.entries[-recent_count:]
    if not recent:
        return None

    memories_text = "\n".join(
        f"- [{e.kind}] (importance {e.importance:.0f}) {e.content}" for e in recent
    )
    prompt = (
        f"You are reflecting on recent experiences. Your mission: {memory.mission}\n\n"
        f"Recent memories:\n{memories_text}\n\n"
        "Synthesize 2-3 key insights from these memories. "
        "What patterns do you notice? What should you focus on? What have you learned?"
    )

    resp = await thinking_model.chat(
        [Message(role="user", content=prompt)],
        temperature=0.7,
        max_tokens=1024,
    )

    memory.reset_cumulative_importance()
    ref_ids = [e.id for e in recent]
    return await memory.add(
        content=resp.content,
        kind="reflection",
        scoring_model=scoring_model,
        embedding_model=embedding_model,
        depth=max(e.depth for e in recent) + 1,
        references=ref_ids,
    )
