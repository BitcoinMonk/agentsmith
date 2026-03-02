"""agentsmith — Python SDK for building autonomous AI agents."""

from .agent import Agent, AgentConfig
from .router import ModelRouter
from .loop import run_agent, ContinuousLoop, CronLoop, OneShotLoop

# Re-export core types for convenience
from .adapters.base import Message, ModelResponse, ToolCall, ModelAdapter
from .tools.registry import ToolDef, ToolRegistry
from .gateways.base import Gateway, IncomingMessage, OutgoingMessage
from .checks.runner import HealthCheck, HealthCheckRunner, CheckResult, CheckStatus
from .identity.traits import TraitSet, derive_traits
from .identity.entropy import collect_entropy, seed_from_string

__all__ = [
    # Core
    "Agent", "AgentConfig",
    "ModelRouter",
    "run_agent", "ContinuousLoop", "CronLoop", "OneShotLoop",
    # Adapters
    "Message", "ModelResponse", "ToolCall", "ModelAdapter",
    # Tools
    "ToolDef", "ToolRegistry",
    # Gateways
    "Gateway", "IncomingMessage", "OutgoingMessage",
    # Checks
    "HealthCheck", "HealthCheckRunner", "CheckResult", "CheckStatus",
    # Identity
    "TraitSet", "derive_traits", "collect_entropy", "seed_from_string",
]
