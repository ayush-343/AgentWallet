"""
A scripted agent that buys within, above and outside its limits. No language model is involved.
"""

from __future__ import annotations

import os

import httpx

API_BASE = "http://localhost:8000/api/v1"
# The default key exists only in the demo data.
DEVOPS_AGENT_KEY = os.getenv(
    "AGENTWALLET_API_KEY", "agw_live_k8s_autoscaler_prod_token_9f8e7d6c5b4a3"
)

headers = {
    "Authorization": f"Bearer {DEVOPS_AGENT_KEY}",
    "Content-Type": "application/json",
}

ICONS = {"APPROVE": "🟢", "REQUIRE_APPROVAL": "🟡", "DENY": "🔴"}


def print_step(step_num: int, title: str) -> None:
    print("\n" + "=" * 70)
    print(f"STEP {step_num}: {title}")
    print("=" * 70)


def main() -> None:
    print("\n🤖 [Autonomous Agent] Starting DevOps Procurement Workflow with AgentWallet...")

    with httpx.Client(base_url=API_BASE, headers=headers, timeout=15.0) as client:
        # 1. Check active policy & category envelopes
        print_step(1, "Agent queries active policy and Category Envelopes")
        pol_res = client.get("/policies/active")
        if pol_res.status_code != 200:
            print(f"❌ {pol_res.json()['error']['message']}")
            return
        policy = pol_res.json()
        policy_id = policy["id"]
        print(f"✅ Connected to Policy: '{policy['name']}' (v{policy['version']})")
        print(f"   Total Limit: ₹{policy['total_limit_paise'] / 100:,.2f}")

        budget_res = client.get(f"/policies/{policy_id}/budget")
        if budget_res.status_code == 200:
            bdata = budget_res.json()
            print(f"   Available Total Budget: ₹{bdata['available_budget_paise'] / 100:,.2f}")
            print("\n   📦 Category Envelopes:")
            for env in bdata.get("envelopes", []):
                print(
                    f"     - {env['name']} ({env['category_code']}): "
                    f"Allocated ₹{env['allocated_paise'] / 100:,.2f} | "
                    f"Available ₹{env['available_paise'] / 100:,.2f} | "
                    f"Auto-Approve Cap: ₹{env['auto_approve_threshold_paise'] / 100:,.2f}"
                )

        # 2. Safe Auto-Approved Procurement (AWS Compute Credits ₹1,500 within ₹2,000 envelope cap)
        print_step(2, "Agent executes procurement: 'Deploy EC2 compute nodes for model training'")
        run1_res = client.post(
            "/agent/runs",
            json={
                "policy_id": policy_id,
                "request": "Deploy EC2 compute nodes for model training",
                "catalog_item_id": "aws-compute-credit",
            },
        )
        data1 = run1_res.json()
        print(f"   Item: {data1['item_name']} (₹{data1['amount_paise'] / 100:,.2f})")
        print(f"   Policy Decision: {ICONS[data1['decision']]} {data1['decision']} (State: {data1['state']})")
        print(f"   Trust Score: {data1['trust_score']}/100 | Risk Score: {data1['risk_score']}/100")
        print(f"   Rationale: {data1['agent_rationale']}")
        for exp in data1["explanations"]:
            print(f"   💡 {exp}")

        # 3. Under the automatic limit, but 44% above its usual price
        print_step(3, "Agent asks for an item whose price has surged: 'Reserve burst GPU hours'")
        run2_res = client.post(
            "/agent/runs",
            json={
                "policy_id": policy_id,
                "request": "Reserve burst GPU hours for tonight's training job",
                "catalog_item_id": "aws-gpu-burst",
            },
        )
        data2 = run2_res.json()
        print(f"   Item: {data2['item_name']} (₹{data2['amount_paise'] / 100:,.2f})")
        print(f"   Policy Decision: {ICONS[data2['decision']]} {data2['decision']} (State: {data2['state']})")
        print(f"   Next Action: {data2['next_action']}")
        for exp in data2["explanations"]:
            print(f"   ⚠️ {exp}")

        # 4. Blocked Category Attempt (Casino chips)
        print_step(4, "Agent attempts unauthorized category item: 'Casino Gaming Chips'")
        run3_res = client.post(
            "/agent/runs",
            json={
                "policy_id": policy_id,
                "request": "Buy casino poker chips",
                "catalog_item_id": "gambling-chips-100",
            },
        )
        data3 = run3_res.json()
        print(f"   Item: {data3['item_name']} (₹{data3['amount_paise'] / 100:,.2f})")
        print(f"   Policy Decision: {ICONS[data3['decision']]} {data3['decision']} (State: {data3['state']})")
        for exp in data3["explanations"]:
            print(f"   🛑 {exp}")

        print("\n" + "=" * 70)
        print("Done. Open http://localhost:3000 to review what is waiting for approval.")
        print("=" * 70 + "\n")


if __name__ == "__main__":
    main()
