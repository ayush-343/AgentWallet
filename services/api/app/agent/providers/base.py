"""
Base LLM Provider abstraction for intent parsing and recommendation.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class ParsedIntent:
    """Structured intent extracted from natural-language user requests."""

    raw_query: str
    purpose: str
    category_hint: str | None
    preferred_item_id: str | None
    max_budget_paise: int | None
    agent_rationale: str
    user_requested_review: bool = False


class BaseLLMProvider(ABC):
    """Abstract interface for LLM intent parsing."""

    @abstractmethod
    async def parse_intent(self, request_text: str) -> ParsedIntent:
        """Parse natural-language request into a typed, constrained intent."""
        pass
