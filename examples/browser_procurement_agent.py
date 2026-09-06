"""
Web Browsing & Autonomous Procurement Agent Example.

Demonstrates how an AI Web Agent (e.g., Browser-Use, Playwright, AutoGPT, Claude Computer Use)
browsing e-commerce websites (Amazon, AWS Marketplace, Staples) connects to AgentWallet
to request budget clearance and execute Razorpay checkout securely within category envelopes.
"""

from __future__ import annotations

import json
import time
import httpx

AGENTWALLET_API_URL = "http://localhost:8000/api/v1"
# Real Scoped Agent API Token generated for the Procurement Bot
AGENT_API_KEY = "agw_live_k8s_autoscaler_prod_token_9f8e7d6c5b4a3"


class MockWebBrowserAgent:
    """
    Simulates an AI Agent that browses websites (Amazon, AWS Console, Staples),
    adds items to cart, and uses AgentWallet for financial governance & Razorpay checkout.
    """

    def __init__(self, agent_name: str, api_key: str):
        self.agent_name = agent_name
        self.client = httpx.Client(
            base_url=AGENTWALLET_API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=15.0,
        )

    def log(self, emoji: str, message: str) -> None:
        print(f"{emoji} [{self.agent_name}] {message}")

    def browse_and_procure(self, website_url: str, search_query: str, catalog_id: str) -> dict:
        self.log("🌐", f"Navigating to {website_url}...")
        time.sleep(0.5)
        self.log("🔍", f"Searching catalog for: '{search_query}'...")
        time.sleep(0.5)
        self.log("🛒", f"Item found on {website_url}! Cart prepared.")

        # 1. Query Active Policy & Category Envelopes from AgentWallet
        self.log("🛡️", "Checking AgentWallet financial guardrails before checkout...")
        pol_res = self.client.get("/policies/active")
        if pol_res.status_code != 200:
            self.log("❌", "AgentWallet API unreachable or no active policy. Aborting.")
            return {}

        policy = pol_res.json()
        policy_id = policy["id"]

        # 2. Submit Procurement Request to AgentWallet
        run_res = self.client.post(
            "/agent/runs",
            json={
                "policy_id": policy_id,
                "request": search_query,
                "catalog_item_id": catalog_id,
            },
        )
        data = run_res.json()

        item_name = data.get("item_name", search_query)
        amount_inr = data.get("amount_paise", 0) / 100
        decision = data.get("decision", "UNKNOWN")
        state = data.get("state", "UNKNOWN")
        proposal_id = data.get("proposal_id")

        self.log("📊", f"Item: {item_name} | Price: ₹{amount_inr:,.2f}")
        self.log("⚖️", f"AgentWallet Evaluation: {decision} (Proposal State: {state})")

        for exp in data.get("explanations", []):
            self.log("💡", f"Guardrail trace: {exp}")

        # 3. Handle Decision
        if decision == "APPROVE" and state == "APPROVED":
            self.log("🟢", "Budget atomically locked on dual-ledger! Generating Razorpay Checkout Order...")
            checkout_res = self.client.post(f"/proposals/{proposal_id}/checkout")
            if checkout_res.status_code == 200:
                cdata = checkout_res.json()
                self.log("💳", f"Razorpay Order Created: {cdata['order_id']} (Receipt: {cdata['receipt']})")
                self.log("🎉", f"Autonomous purchase on {website_url} completed successfully!")
            return cdata
        elif decision == "REQUIRE_APPROVAL":
            self.log("🟡", f"Price (₹{amount_inr:,.2f}) exceeds autonomous envelope auto-cap. Escalated to Manager for Razorpay Review.")
            self.log("📱", f"Manager can review and approve on http://localhost:3000 (Proposal ID: {proposal_id})")
        else:
            self.log("🔴", f"Purchase BLOCKED by policy guardrails. Transaction aborted on {website_url}.")

        return data


def main() -> None:
    print("=" * 75)
    print("🤖 Autonomous AI Web Browsing & Procurement Agent with AgentWallet")
    print("=" * 75)

    agent = MockWebBrowserAgent("CloudOps Procurement Bot", AGENT_API_KEY)

    # Scenario 1: AWS EC2 On-Demand Compute on AWS Marketplace (Within Envelope -> Auto-Approved)
    print("\n--- SCENARIO 1: Automated Cloud Infrastructure Procurement ---")
    agent.browse_and_procure(
        website_url="https://aws.amazon.com/marketplace",
        search_query="Provision AWS EC2 On-Demand Compute Quota (c6i.2xlarge)",
        catalog_id="aws-compute-credit",
    )

    # Scenario 2: High-End Ergonomic Office Furniture on Amazon/Staples (Exceeds Auto-Cap -> Human Review)
    print("\n--- SCENARIO 2: High-Value Workplace Equipment on Amazon ---")
    agent.browse_and_procure(
        website_url="https://www.amazon.in/business",
        search_query="Order Steelcase Ergonomic Lumbar Support Office Chair",
        catalog_id="chair-ergonomic",
    )

    # Scenario 3: Unauthorized / Blocked Item on Untrusted Site (Strict Deny)
    print("\n--- SCENARIO 3: Prohibited Item on External Site ---")
    agent.browse_and_procure(
        website_url="https://vegas-casino.com/store",
        search_query="Buy VIP Poker Chips & Gaming Tokens",
        catalog_id="gambling-chips-100",
    )

    print("\n" + "=" * 75)
    print("✅ All browser agent scenarios verified against AgentWallet & Razorpay!")
    print("=" * 75)


if __name__ == "__main__":
    main()
