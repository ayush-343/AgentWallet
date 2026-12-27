"""
AgentWallet written as tools a language model can call, with Gemini-style declarations.

The run below is scripted and calls no model: it shows what each tool returns.
"""

from __future__ import annotations

import os
from typing import Any

import httpx

AGENTWALLET_API_URL = os.getenv("AGENTWALLET_API_URL", "http://localhost:8000/api/v1")
# The default key exists only in the demo data.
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
                    "order_id": cdata["order_id"],
                    "simulated": cdata["simulated"],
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

ICONS = {"REQUIRE_APPROVAL": "🟡", "DENY": "🔴"}

SCRIPT = [
    ("Our cluster load is at 92%. Buy more EC2 compute.", "aws-compute-credit"),
    ("Reserve burst GPU hours for tonight's training job.", "aws-gpu-burst"),
    ("Buy casino tokens for the team celebration.", "gambling-chips-100"),
]


def main() -> None:
    wallet = AgentWalletClient()

    print("\n🔧 check_wallet_status()")
    status = wallet.check_wallet_status()
    if "error" in status:
        print(f"   ❌ {status['error']}")
        return
    print(f"   {status['policy_name']}: ₹{status['available_liquid_inr']:,.2f} available")
    for env in status["category_envelopes"]:
        print(f"   - {env['name']}: ₹{env['available_inr']:,.2f}")

    for request, item_id in SCRIPT:
        print(f"\n🔧 request_purchase({request!r})")
        result = wallet.request_purchase(request, catalog_item_id=item_id)
        icon = "🟢" if result["status"] == "APPROVED" else ICONS.get(result["status"], "❌")
        print(f"   {icon} {result['status']}: {result['item_name']}, ₹{result['amount_inr']:,.2f}")
        for explanation in result["explanations"]:
            print(f"   - {explanation}")
        if "order_id" in result:
            kind = "Simulated order" if result["simulated"] else "Razorpay order"
            print(f"   {kind} {result['order_id']}")

    print("\nDone. Open http://localhost:3000 to pay or approve.\n")


if __name__ == "__main__":
    main()
