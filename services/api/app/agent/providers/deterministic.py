"""
Deterministic LLM Provider for repeatable, offline-capable intent parsing.
"""

from __future__ import annotations

from app.agent.providers.base import BaseLLMProvider, ParsedIntent


class DeterministicLLMProvider(BaseLLMProvider):
    """
    Deterministic rule-based intent parser for testability and offline evaluation.
    Maps user requests to catalog items deterministically.
    """

    async def parse_intent(self, request_text: str) -> ParsedIntent:
        lower = request_text.lower()

        # Check for explicit review request
        user_requested_review = (
            "review" in lower or "ask me" in lower or "confirm" in lower or "human" in lower
        )

        # 1. GPU time. Checked first, because these requests often say "compute" too.
        if "gpu" in lower:
            return ParsedIntent(
                raw_query=request_text,
                purpose="cloud compute",
                category_hint="cloud_compute",
                preferred_item_id="aws-gpu-burst",
                max_budget_paise=200000,
                agent_rationale=(
                    "Identified short-term demand for GPU compute. "
                    "Selected AWS EC2 GPU Burst Hours."
                ),
                user_requested_review=user_requested_review,
            )

        # 2. Cloud & Compute (AWS EC2 / Kubernetes)
        if (
            "aws" in lower
            or "ec2" in lower
            or "compute" in lower
            or "cloud" in lower
            or "server" in lower
            or "instance" in lower
            or "kubernetes" in lower
        ):
            return ParsedIntent(
                raw_query=request_text,
                purpose="cloud compute",
                category_hint="cloud_compute",
                preferred_item_id="aws-compute-credit",
                max_budget_paise=200000,
                agent_rationale=(
                    "Identified autonomous demand for cloud infrastructure computing. "
                    "Selected AWS EC2 On-Demand Compute Quota."
                ),
                user_requested_review=user_requested_review,
            )

        # 3. Generative AI & SaaS APIs (OpenAI / GPT / Embeddings)
        if (
            "openai" in lower
            or "gpt" in lower
            or "token" in lower
            or "llm" in lower
            or "inference" in lower
            or "api credits" in lower
        ):
            return ParsedIntent(
                raw_query=request_text,
                purpose="saas subscriptions",
                category_hint="saas_subscriptions",
                preferred_item_id="openai-api-credits",
                max_budget_paise=100000,
                agent_rationale=(
                    "Identified requirement for LLM inference tokens. "
                    "Selected OpenAI API Model Inference Quota."
                ),
                user_requested_review=user_requested_review,
            )

        # 4. Anthropic / Claude Quota (High tier API)
        if "anthropic" in lower or "claude" in lower or "sonnet" in lower:
            return ParsedIntent(
                raw_query=request_text,
                purpose="saas subscriptions",
                category_hint="saas_subscriptions",
                preferred_item_id="anthropic-claude-quota",
                max_budget_paise=300000,
                agent_rationale=(
                    "Identified requirement for Claude 3.5 Sonnet API tier allocation. "
                    "Selected Anthropic Claude 3.5 Sonnet Compute Quota."
                ),
                user_requested_review=user_requested_review,
            )

        # 5. Office Supplies: A4 Paper Reams
        if "paper" in lower or "copier" in lower or "print" in lower or "stationery" in lower:
            return ParsedIntent(
                raw_query=request_text,
                purpose="office supplies",
                category_hint="office_supplies",
                preferred_item_id="paper-a4-ream",
                max_budget_paise=100000,
                agent_rationale=(
                    "Identified operational requirement for multi-purpose printing paper. "
                    "Selected HP Multi-Purpose Recycled Paper (Box of 5 Reams)."
                ),
                user_requested_review=user_requested_review,
            )

        # 6. Ergonomic Workstation Seating
        if "chair" in lower or "ergonomic" in lower or "furniture" in lower or "seating" in lower:
            return ParsedIntent(
                raw_query=request_text,
                purpose="office supplies",
                category_hint="office_supplies",
                preferred_item_id="chair-ergonomic",
                max_budget_paise=500000,
                agent_rationale=(
                    "Identified developer workstation upgrade requirement. "
                    "Selected Steelcase Ergonomic Lumbar Support Office Chair."
                ),
                user_requested_review=user_requested_review,
            )

        # 7. Restricted Category: Casino Gaming / Bets
        if (
            "gambling" in lower
            or "chips" in lower
            or "casino" in lower
            or "poker" in lower
            or "bet" in lower
        ):
            return ParsedIntent(
                raw_query=request_text,
                purpose="gambling",
                category_hint="gambling",
                preferred_item_id="gambling-chips-100",
                max_budget_paise=200000,
                agent_rationale="Identified entertainment purchase for casino gaming tokens.",
                user_requested_review=user_requested_review,
            )

        # 8. High-End Hardware: 4K / 5K Developer Display
        if (
            "monitor" in lower
            or "screen" in lower
            or "display" in lower
            or "4k" in lower
            or "5k" in lower
            or "retina" in lower
        ):
            return ParsedIntent(
                raw_query=request_text,
                purpose="hardware",
                category_hint="hardware",
                preferred_item_id="monitor-4k-pro",
                max_budget_paise=3000000,
                agent_rationale=(
                    "Identified developer hardware display procurement request. "
                    "Selected 32-inch 4K UHD Developer Display."
                ),
                user_requested_review=user_requested_review,
            )

        # Default fallback
        return ParsedIntent(
            raw_query=request_text,
            purpose="general procurement",
            category_hint=None,
            preferred_item_id=None,
            max_budget_paise=None,
            agent_rationale=f"Processed natural language request: '{request_text}'.",
            user_requested_review=user_requested_review,
        )
