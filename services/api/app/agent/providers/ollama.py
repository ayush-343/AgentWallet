"""
Local Ollama LLM Provider for natural language intent parsing and recommendation.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.agent.providers.base import BaseLLMProvider, ParsedIntent
from app.agent.providers.deterministic import DeterministicLLMProvider
from app.config import get_settings

logger = logging.getLogger("agent.providers.ollama")

SYSTEM_INTENT_PROMPT = """Extract structured procurement intent from user requests.
Respond strictly with a JSON object matching this schema:
{
  "purpose": "short purpose descriptor (e.g. 'office supplies', 'electronics')",
  "category_hint": "category string (e.g. 'office_supplies', 'electronics', 'gambling')",
  "preferred_item_id": "catalog item id if known (e.g. 'paper-a4-ream', 'chair-ergonomic', 'gambling-chips-100', 'monitor-4k-pro'), or null",
  "max_budget_paise": integer in paise (e.g. 100000 for ₹1,000) or null,
  "agent_rationale": "one concise sentence explaining the recommendation",
  "user_requested_review": boolean (true only if user asked for manual review)
}
No markdown formatting, no commentary, only the raw JSON object."""


def clean_llm_json_output(content_str: str) -> dict[str, Any]:
    """Clean thinking tags and markdown fences from reasoning models like Qwen/DeepSeek."""
    cleaned = content_str.strip()

    # 1. Remove <think>...</think> blocks from reasoning models
    cleaned = re.sub(r"<think>.*?</think>", "", cleaned, flags=re.DOTALL).strip()

    # 2. Strip markdown code fences (```json ... ``` or ``` ...)
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    # 3. Find first { and last }
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]

    return json.loads(cleaned)


class OllamaLLMProvider(BaseLLMProvider):
    """
    Connects to local Ollama instance (e.g. qwen3.5, qwen2.5, llama3, mistral)
    to extract procurement intent with structured JSON output.
    """

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout_seconds: float = 12.0,
    ) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self.model = model or settings.OLLAMA_MODEL
        self.timeout_seconds = timeout_seconds
        self._fallback_provider = DeterministicLLMProvider()

    async def parse_intent(self, request_text: str) -> ParsedIntent:
        """Call local Ollama to parse natural language request into structured intent."""
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                payload: dict[str, Any] = {
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": SYSTEM_INTENT_PROMPT},
                        {"role": "user", "content": request_text},
                    ],
                    "format": "json",
                    "stream": False,
                    "options": {
                        "temperature": 0.1,
                    },
                }

                response = await client.post(
                    f"{self.base_url}/api/chat",
                    json=payload,
                )

                if response.status_code == 200:
                    data = response.json()
                    content_str = data.get("message", {}).get("content", "{}")
                    parsed_json = clean_llm_json_output(content_str)

                    # Extract fields with safe defaults
                    purpose = parsed_json.get("purpose") or "office supplies"
                    category_hint = parsed_json.get("category_hint")
                    preferred_item_id = parsed_json.get("preferred_item_id")
                    max_budget_paise = parsed_json.get("max_budget_paise")
                    agent_rationale = (
                        parsed_json.get("agent_rationale")
                        or f"Selected item based on request: '{request_text}'"
                    )
                    user_requested_review = bool(
                        parsed_json.get("user_requested_review", False)
                    )

                    logger.info(
                        "Ollama (%s) successfully parsed intent for '%s'",
                        self.model,
                        request_text,
                    )
                    return ParsedIntent(
                        raw_query=request_text,
                        purpose=str(purpose).lower(),
                        category_hint=str(category_hint).lower() if category_hint else None,
                        preferred_item_id=str(preferred_item_id) if preferred_item_id else None,
                        max_budget_paise=int(max_budget_paise) if max_budget_paise else None,
                        agent_rationale=str(agent_rationale),
                        user_requested_review=user_requested_review,
                    )
                else:
                    logger.warning(
                        "Ollama returned HTTP %d: %s. Falling back to deterministic provider.",
                        response.status_code,
                        response.text,
                    )
        except Exception as err:
            logger.warning(
                "Ollama connection failed (%s). Falling back to deterministic provider.",
                err,
            )

        # Graceful fallback to deterministic provider so the system remains resilient
        return await self._fallback_provider.parse_intent(request_text)
