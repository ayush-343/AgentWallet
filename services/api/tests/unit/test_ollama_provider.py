"""
Unit tests for OllamaLLMProvider intent parsing and fallback.
"""

import pytest

from app.agent.providers.ollama import OllamaLLMProvider


@pytest.mark.asyncio
async def test_ollama_fallback_when_unreachable() -> None:
    # Point to a non-existent port to test seamless fallback
    provider = OllamaLLMProvider(
        base_url="http://localhost:59999", model="llama3", timeout_seconds=0.5
    )

    intent = await provider.parse_intent("Buy A4 copier paper for office printing")
    assert intent.purpose == "office supplies"
    assert intent.preferred_item_id == "paper-a4-ream"
    assert "paper" in intent.agent_rationale.lower()

