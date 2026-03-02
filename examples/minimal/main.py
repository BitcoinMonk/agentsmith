"""Minimal agent — ~20 lines to get an agent thinking.

Requirements:
    pip install agentsmith[openai]
    export OPENAI_API_KEY=your-key  # or use any OpenAI-compatible endpoint

Usage:
    python examples/minimal/main.py
"""

import asyncio
from agentsmith import Agent, AgentConfig, ModelRouter, ToolRegistry, run_agent

config = {
    "models": {
        "default": {
            "adapter": "openai_compat",
            "model": "gpt-4o-mini",
            # "base_url": "http://localhost:11434/v1",  # uncomment for Ollama
            # "model": "qwen2.5:7b",
        },
    },
    "routing": {"thinking": "default"},
}

router = ModelRouter(config)
registry = ToolRegistry()

agent = Agent(
    config=AgentConfig(
        name="minimal",
        system_prompt="You are a helpful assistant. Be concise.",
    ),
    router=router,
    registry=registry,
)

# One-shot: ask a question, get an answer
result = asyncio.run(run_agent(agent, mode="oneshot", message="What is Bitcoin?"))
print(result)
