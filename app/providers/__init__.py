from .base import LLMProvider, LLMResponse, ProviderError, ToolCall
from .mock import MockProvider
from .openai_compat import OpenAICompatProvider
from .anthropic import AnthropicProvider

__all__ = ["LLMProvider", "LLMResponse", "ProviderError", "ToolCall", "get_provider"]

DEFAULT_MODELS = {
    "xai": "grok-4",
    "openai": "gpt-4o-mini",
    "anthropic": "claude-sonnet-4-5",
    "mock": "mock",
}


def get_provider(name: str) -> LLMProvider:
    if name == "mock":
        return MockProvider()
    if name == "xai":
        return OpenAICompatProvider("xai", "https://api.x.ai/v1", "XAI_API_KEY")
    if name == "openai":
        return OpenAICompatProvider("openai", "https://api.openai.com/v1", "OPENAI_API_KEY")
    if name == "anthropic":
        return AnthropicProvider()
    raise ProviderError(f"unknown provider: {name}")
