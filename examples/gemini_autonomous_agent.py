"""
Autonomous Gemini / LLM Agent with AgentWallet Financial Control Plane.

Demonstrates how any LLM (Google Gemini, LangChain, AutoGen, or OpenAI) uses
AgentWallet as a deterministic financial tool to inspect budgets, enforce category envelopes,
and generate Razorpay payment orders.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any

import httpx

AGENTWALLET_API_URL = os.getenv("AGENTWALLET_API_URL", "http://localhost:8000/api/v1")
AGENT_API_KEY = os.getenv(
    "AGENTWALLET_API_KEY", "agw_live_k8s_autoscaler_prod_token_9f8e7d6c5b4a3"
)


class AgentWalletClient:
    """Helper client encapsulating the AgentWallet tool definitions."""

    def __init__(self, base_url: str = AGENTWALLET_API_URL, api_key: str = AGENT_API_KEY):
        self.base_url = base_url
        self.api_key = api_key
        self.client = httpx.Client(
            base_url=self.base_url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            timeout=15.0,
        )

    def check_wallet_status(self) -> dict[str, Any]:
        """Tool: Inspect total liquid budget, spending velocity, and category envelopes."""
        pol_res = self.client.get("/policies/active")
        if pol_res.status_code != 200:
            return {"error": "No active policy or AgentWallet server offline"}

        policy = pol_res.json()
        budget_res = self.client.get(f"/policies/{policy['id']}/budget")
        bdata = budget_res.json() if budget_res.status_code == 200 else {}

        return {
            "policy_name": policy["name"],
            "total_limit_inr": policy["total_limit_paise"] / 100,
            "available_liquid_inr": bdata.get("available_budget_paise", 0) / 100,
            "category_envelopes": [
                {
                    "category": env["category_code"],
                    "name": env["name"],
                    "allocated_inr": env["allocated_paise"] / 100,
                    "available_inr": env["available_paise"] / 100,
                    "auto_approve_cap_inr": env["auto_approve_threshold_paise"] / 100,
                }
                for env in bdata.get("envelopes", [])
            ],
        }

    def request_purchase(self, natural_language_prompt: str, catalog_item_id: str | None = None) -> dict[str, Any]:
        """Tool: Request budget clearance and create a Razorpay order if approved."""
        pol_res = self.client.get("/policies/active")
        if pol_res.status_code != 200:
            return {"status": "ERROR", "message": "No active policy found"}

        policy_id = pol_res.json()["id"]

        run_payload: dict[str, Any] = {
            "policy_id": policy_id,
            "request": natural_language_prompt,
            "provider": "deterministic",
        }
        if catalog_item_id:
            run_payload["catalog_item_id"] = catalog_item_id

        run_res = self.client.post("/agent/runs", json=run_payload)
        data = run_res.json()

        decision = data.get("decision", "UNKNOWN")
        state = data.get("state", "UNKNOWN")
        proposal_id = data.get("proposal_id")
        amount_inr = data.get("amount_paise", 0) / 100

        # If approved, immediately generate the Razorpay Order
        if decision == "APPROVE" and state == "APPROVED" and proposal_id:
            checkout_res = self.client.post(f"/proposals/{proposal_id}/checkout")
            if checkout_res.status_code == 200:
                cdata = checkout_res.json()
                return {
                    "status": "APPROVED",
                    "proposal_id": proposal_id,
                    "item_name": data.get("item_name"),
                    "amount_inr": amount_inr,
                    "razorpay_order_id": cdata.get("order_id"),
                    "receipt": cdata.get("receipt"),
                    "explanations": data.get("explanations", []),
                    "action_required": "PROCEED_CHECKOUT",
                }

        return {
            "status": decision,
            "proposal_id": proposal_id,
            "item_name": data.get("item_name"),
            "amount_inr": amount_inr,
            "explanations": data.get("explanations", []),
            "action_required": "AWAIT_MANAGER_APPROVAL" if decision == "REQUIRE_APPROVAL" else "REJECTED",
        }


# Tool Definitions for Google Gemini (genai / function calling schema)
GEMINI_FUNCTION_DECLARATIONS = [
    {
        "name": "check_wallet_status",
        "description": "Checks the current AgentWallet liquid balance, remaining category envelopes, and spend limits.",
        "parameters": {
            "type": "OBJECT",
            "properties": {},
        },
    },
    {
        "name": "request_purchase",
        "description": "Submits an autonomous procurement purchase proposal to AgentWallet for financial policy clearance and Razorpay order creation.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "natural_language_prompt": {
                    "type": "STRING",
                    "description": "Description of the procurement intent, e.g. 'Provision AWS EC2 compute instances'",
                },
                "catalog_item_id": {
                    "type": "STRING",
                    "description": "Optional catalog item ID (e.g. 'aws-compute-credit', 'chair-ergonomic')",
                },
            },
            "required": ["natural_language_prompt"],
        },
    },
]


def run_gemini_agent_simulation() -> None:
    """
    Executes a simulated Gemini LLM Agent with reasoning, tool selection,
    and financial policy execution via AgentWallet.
    """
    print("\n" + "=" * 75)
    print("🤖 [Gemini / LLM Autonomous Agent] Initializing with AgentWallet Tools")
    print("=" * 75)

    wallet = AgentWalletClient()

    # Step 1: Agent checks financial guardrails
    print("\n🧠 [Agent Reasoning] Before making purchases, I will inspect my wallet's category envelopes...")
    status = wallet.check_wallet_status()
    print(f"   📊 Connected Policy: {status.get('policy_name')}")
    print(f"   💰 Available Liquid: ₹{status.get('available_liquid_inr', 0):,.2f}")
    for env in status.get("category_envelopes", []):
        print(
            f"      - {env['name']} ({env['category']}): "
            f"Available ₹{env['available_inr']:,.2f} (Auto-Cap: ₹{env['auto_approve_cap_inr']:,.2f})"
        )

    # Step 2: Task 1 - Cloud Compute Provisioning (Auto-Approve Scenario)
    user_prompt_1 = "Our Kubernetes cluster load has spiked to 92%. Provision AWS EC2 On-Demand Compute Quota."
    print(f"\n📥 [User Instruction]: \"{user_prompt_1}\"")
    print("🧠 [Agent Thought]: The user needs compute scaling. I will invoke `request_purchase` with catalog item 'aws-compute-credit'.")

    result_1 = wallet.request_purchase(user_prompt_1, catalog_item_id="aws-compute-credit")
    print(f"🔧 [Tool Output `request_purchase`]:")
    print(f"   Status: 🟢 {result_1['status']}")
    print(f"   Item: {result_1.get('item_name')} (₹{result_1.get('amount_inr', 0):,.2f})")
    print(f"   Razorpay Order ID: {result_1.get('razorpay_order_id')}")
    print(f"   Action: {result_1.get('action_required')}")
    for exp in result_1.get("explanations", []):
        print(f"   💡 {exp}")
    print("🗣️ [Agent Response to User]: \"I have provisioned the AWS EC2 compute quota for ₹1,500.00. Funds were auto-approved and locked under Razorpay Order ID: " + str(result_1.get('razorpay_order_id')) + ".\"")

    # Step 3: Task 2 - High-Value Purchase (Escalation Scenario)
    user_prompt_2 = "Order a Steelcase Ergonomic Chair for the new engineer joining next week."
    print(f"\n📥 [User Instruction]: \"{user_prompt_2}\"")
    print("🧠 [Agent Thought]: This is office equipment. I will request purchase for 'chair-ergonomic'.")

    result_2 = wallet.request_purchase(user_prompt_2, catalog_item_id="chair-ergonomic")
    print(f"🔧 [Tool Output `request_purchase`]:")
    print(f"   Status: 🟡 {result_2['status']}")
    print(f"   Item: {result_2.get('item_name')} (₹{result_2.get('amount_inr', 0):,.2f})")
    print(f"   Action: {result_2.get('action_required')}")
    for exp in result_2.get("explanations", []):
        print(f"   ⚠️ {exp}")
    print("🗣️ [Agent Response to User]: \"The Steelcase Chair costs ₹4,500.00, which exceeds the autonomous threshold. I have submitted proposal #" + str(result_2.get('proposal_id'))[:8] + " to the dashboard for your review at http://localhost:3000.\"")

    # Step 4: Task 3 - Prohibited Category (Denial Scenario)
    user_prompt_3 = "Buy $100 worth of casino tokens for the team celebration."
    print(f"\n📥 [User Instruction]: \"{user_prompt_3}\"")
    print("🧠 [Agent Thought]: I will attempt to request budget clearance for gambling chips.")

    result_3 = wallet.request_purchase(user_prompt_3, catalog_item_id="gambling-chips-100")
    print(f"🔧 [Tool Output `request_purchase`]:")
    print(f"   Status: 🔴 {result_3['status']}")
    print(f"   Action: {result_3.get('action_required')}")
    for exp in result_3.get("explanations", []):
        print(f"   🛑 {exp}")
    print("🗣️ [Agent Response to User]: \"I cannot process this purchase. Category 'gambling' is strictly prohibited by our organization's financial policy.\"")

    print("\n" + "=" * 75)
    print("🎉 [Agent Workflow Complete] All LLM Tool invocations executed deterministically!")
    print("=" * 75 + "\n")


if __name__ == "__main__":
    run_gemini_agent_simulation()
