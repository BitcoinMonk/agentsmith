"""Full-featured agent — all modules wired together.

Demonstrates: model routing, tool registration, memory, health checks,
identity/traits, CLI gateway, and loop runner.

Requirements:
    pip install agentsmith[anthropic]
    export ANTHROPIC_API_KEY=your-key

Usage:
    python examples/full/main.py
"""

import asyncio
import logging
import os

from agentsmith import (
    Agent, AgentConfig, ModelRouter, ToolRegistry, ToolDef,
    run_agent, ContinuousLoop,
    HealthCheckRunner, CheckResult, CheckStatus,
    derive_traits, seed_from_string,
)
from agentsmith.gateways import CLIGateway, IncomingMessage, OutgoingMessage
from agentsmith.memory import MemoryStream
from agentsmith.tools.shell import run_shell
from agentsmith.tools.web import web_search, fetch_url

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


# --- Config ---

CONFIG = {
    "models": {
        "claude": {
            "adapter": "anthropic",
            "model": "claude-sonnet-4-20250514",
            "api_key": "${ANTHROPIC_API_KEY}",
        },
    },
    "routing": {
        "thinking": "claude",
        "scoring": "claude",
        "embedding": "claude",
    },
}


# --- Identity ---

seed = seed_from_string("example-agent-seed")
traits = derive_traits(seed, domain_pool=[
    "software engineering", "systems design", "automation",
    "data analysis", "problem solving", "documentation",
])
print(f"Traits: {traits}")


# --- Tools ---

registry = ToolRegistry()

# Register shell tool
registry.register(ToolDef(
    name="shell",
    description="Run a shell command and return output. Use for file operations, git, etc.",
    parameters={
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "Shell command to execute"},
        },
        "required": ["command"],
    },
    func=lambda command: run_shell(command),
))


# --- Health Checks ---

runner = HealthCheckRunner()


async def check_api_key() -> CheckResult:
    if os.environ.get("ANTHROPIC_API_KEY"):
        return CheckResult(name="api_key", status=CheckStatus.OK, message="Set")
    return CheckResult(name="api_key", status=CheckStatus.FAIL, message="ANTHROPIC_API_KEY not set")

runner.register_func("api_key", check_api_key)


# --- Agent ---

router = ModelRouter(CONFIG)

agent = Agent(
    config=AgentConfig(
        name="full-example",
        system_prompt=f"""You are a capable assistant with the following personality:
- Temperament: {traits.temperament}
- Thinking styles: {', '.join(traits.thinking_styles)}
- Domains: {', '.join(traits.domains)}

You have access to tools. Be concise and helpful.""",
    ),
    router=router,
    registry=registry,
)


# --- Main ---

async def main():
    # Run health checks first
    results = await runner.run_all()
    print(runner.summary(results))

    if any(not r.ok for r in results):
        print("\nHealth checks failed. Fix issues and retry.")
        return

    # Interactive CLI mode
    gateway = CLIGateway(prompt="you> ", agent_name="smith")

    async def handle(msg: IncomingMessage) -> str:
        return await agent.think(msg.text)

    await gateway.start(handle)


if __name__ == "__main__":
    asyncio.run(main())
