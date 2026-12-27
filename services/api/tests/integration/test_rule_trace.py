"""
What the dashboard shows about a decision: every rule, and the numbers that rule used.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from tests.helpers import budget, buy, create_key, edit_policy, proposal

pytestmark = pytest.mark.usefixtures("seeded")


async def test_the_saved_proposal_keeps_the_full_trace(client: AsyncClient) -> None:
    """It was shown right after the run, then lost when the page was reloaded."""
    run = await buy(client, "Buy copier paper")
    saved = (await proposal(client, run["proposal_id"]))["evaluation"]
    assert len(saved["rule_trace"]) > 15
    assert saved["rule_trace"] == run["rule_trace"]
    assert saved["explanations"] == run["explanations"]


async def test_the_explanation_uses_the_envelopes_own_threshold(client: AsyncClient) -> None:
    """₹2,400 of SaaS is over that envelope's ₹1,000, not only over the policy's ₹2,000."""
    run = await buy(client, "Buy Claude", catalog_item_id="anthropic-claude-quota")
    assert run["reason_codes"] == ["AMOUNT_THRESHOLD_REVIEW"]
    assert "₹1,000.00" in run["explanations"][0]
    saved = (await proposal(client, run["proposal_id"]))["evaluation"]
    assert "₹1,000.00" in saved["explanations"][0]


async def test_the_explanation_uses_the_agents_own_cap(client: AsyncClient) -> None:
    key = await create_key(client, max_tx_amount_paise=100000)
    run = await buy(
        client, "Buy EC2 compute", key=key["raw_key"], catalog_item_id="aws-compute-credit"
    )
    assert run["reason_codes"] == ["PER_TX_LIMIT_EXCEEDED"]
    assert "₹1,500.00" in run["explanations"][0]
    assert "₹1,000.00" in run["explanations"][0]


async def test_each_limit_that_failed_is_explained(client: AsyncClient) -> None:
    await edit_policy(client, daily_limit_paise=50000, total_limit_paise=60000)
    run = await buy(client, "Buy copier paper")
    assert run["reason_codes"] == ["INSUFFICIENT_AVAILABLE_BUDGET", "DAILY_LIMIT_EXCEEDED"]
    assert "₹600.00" in run["explanations"][0]
    assert "₹500.00" in run["explanations"][1]


async def test_a_merchant_removed_from_the_allowlist_is_refused(client: AsyncClient) -> None:
    await edit_policy(client, allowed_merchant_ids=["aws-cloud-india"])
    run = await buy(client, "Buy copier paper")
    assert (run["decision"], run["reason_codes"]) == ("DENY", ["MERCHANT_BLOCKED"])
    assert "Staples Corporate Solutions" in run["explanations"][0]
    assert (await budget(client))["total_committed_paise"] == 0
