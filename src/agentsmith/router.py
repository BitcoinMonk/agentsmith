"""Model router — maps task types to model adapters."""

from __future__ import annotations

import os
from typing import Any

from .adapters.base import ModelAdapter

# Lazy adapter registry — only import when actually used
_adapter_registry: dict[str, type[ModelAdapter]] | None = None


def _get_adapter_classes() -> dict[str, type[ModelAdapter]]:
    global _adapter_registry
    if _adapter_registry is None:
        _adapter_registry = {}
        try:
            from .adapters.openai_compat import OpenAICompatAdapter
            _adapter_registry["openai_compat"] = OpenAICompatAdapter
        except ImportError:
            pass
        try:
            from .adapters.anthropic import AnthropicAdapter
            _adapter_registry["anthropic"] = AnthropicAdapter
        except ImportError:
            pass
    return _adapter_registry

TASK_TYPES = ("thinking", "scoring", "embedding", "reflection", "planning")


class ModelRouter:

    def __init__(self, config: dict[str, Any]):
        self.model_defs = config.get("models", {})
        self.default_routing = config.get("routing", {})
        self._adapters: dict[str, ModelAdapter] = {}

    def register_adapter_class(self, name: str, cls: type[ModelAdapter]):
        """Register a custom adapter class for use in routing configs."""
        _get_adapter_classes()[name] = cls

    def _resolve_env(self, val: str | None) -> str | None:
        if val and val.startswith("${") and val.endswith("}"):
            return os.environ.get(val[2:-1])
        return val

    def _get_adapter(self, model_name: str) -> ModelAdapter:
        if model_name in self._adapters:
            return self._adapters[model_name]

        defn = self.model_defs.get(model_name)
        if not defn:
            raise ValueError(f"Unknown model: {model_name}")

        adapter_type = defn["adapter"]
        cls = _get_adapter_classes().get(adapter_type)
        if not cls:
            raise ValueError(f"Unknown adapter type: {adapter_type}")

        kwargs: dict[str, Any] = {"model": defn["model"]}
        if "base_url" in defn:
            kwargs["base_url"] = defn["base_url"]
        if "api_key" in defn:
            kwargs["api_key"] = self._resolve_env(defn["api_key"])

        adapter = cls(**kwargs)
        self._adapters[model_name] = adapter
        return adapter

    def get(self, task: str, overrides: dict[str, str] | None = None) -> ModelAdapter:
        """Resolve: overrides -> global routing -> fallback to 'thinking'."""
        model_name = None
        if overrides:
            model_name = overrides.get(task)
        if not model_name:
            model_name = self.default_routing.get(task)
        if not model_name:
            model_name = self.default_routing.get("thinking")
        if not model_name:
            raise ValueError(f"No model configured for task '{task}' and no thinking fallback")
        return self._get_adapter(model_name)
