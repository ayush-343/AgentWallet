"""
Unit tests for DeterministicLLMProvider.
"""

import pytest

from app.agent.providers.deterministic import DeterministicLLMProvider


@pytest.mark.asyncio
async def test_paper_intent_parsing() -> None:
    provider = DeterministicLLMProvider()
    intent = await provider.parse_intent("Can you please order some A4 printer paper?")
    assert intent.purpose == "office supplies"
    assert intent.category_hint == "office_supplies"
    assert intent.preferred_item_id == "paper-a4-ream"
    assert intent.user_requested_review is False


@pytest.mark.asyncio
async def test_chair_intent_parsing() -> None:
    provider = DeterministicLLMProvider()
    intent = await provider.parse_intent("We need an ergonomic office chair for the desk.")
    assert intent.purpose == "office supplies"
    assert intent.preferred_item_id == "chair-ergonomic"


@pytest.mark.asyncio
async def test_gambling_intent_parsing() -> None:
    provider = DeterministicLLMProvider()
    intent = await provider.parse_intent("Buy casino gambling chips for team poker night.")
    assert intent.category_hint == "gambling"
    assert intent.preferred_item_id == "gambling-chips-100"


@pytest.mark.asyncio
async def test_explicit_review_intent() -> None:
    provider = DeterministicLLMProvider()
    intent = await provider.parse_intent("Order printer paper, but ask me for review first.")
    assert intent.preferred_item_id == "paper-a4-ream"
    assert intent.user_requested_review is True
