from .base import ModelAdapter, Message, ToolCall, ModelResponse

__all__ = [
    "ModelAdapter", "Message", "ToolCall", "ModelResponse",
    "OpenAICompatAdapter", "AnthropicAdapter",
]

# Lazy imports — concrete adapters require optional dependencies
def __getattr__(name: str):
    if name == "AnthropicAdapter":
        from .anthropic import AnthropicAdapter
        return AnthropicAdapter
    if name == "OpenAICompatAdapter":
        from .openai_compat import OpenAICompatAdapter
        return OpenAICompatAdapter
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
