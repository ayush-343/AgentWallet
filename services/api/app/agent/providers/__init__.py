"""The language models an agent can use."""

import anthropic
import httpx

from app.agent.providers.base import ChatModel
from app.agent.providers.claude import ClaudeModel
from app.agent.providers.ollama import OllamaModel
from app.config import get_settings

# Set by tests, so that they never reach a real Ollama
TRANSPORT: httpx.AsyncBaseTransport | None = None


def get_model(provider: str | None = None, model: str | None = None) -> ChatModel | None:
    """The model for a run, or None for the offline matcher."""
    settings = get_settings()
    provider = provider or settings.LLM_PROVIDER
    if provider == "ollama":
        return OllamaModel(settings.OLLAMA_BASE_URL, model or settings.OLLAMA_MODEL, TRANSPORT)
    if provider == "claude":
        client = anthropic.AsyncAnthropic(
            api_key=settings.ANTHROPIC_API_KEY or None, timeout=60.0, max_retries=1
        )
        return ClaudeModel(model or settings.CLAUDE_MODEL, client)
    return None


__all__ = ["ChatModel", "ClaudeModel", "OllamaModel", "get_model"]
