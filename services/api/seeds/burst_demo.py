"""
Demo: six purchases of ₹900 at the same moment, when an agent has ₹5,000 left to spend today.
Five fit. "Reset the demo" in the dashboard undoes it.

    npm run demo:burst
"""

from __future__ import annotations

import asyncio
import os
import sys
import time
from dataclasses import dataclass

import httpx

from app.config import get_settings
from seeds.seed_demo import DEMO_AGENT_KEYS

LEFT_TODAY_PAISE = 500000
ITEM_ID = "aws-lambda-requests"  # ₹900


@dataclass(frozen=True)
class Result:
    decision: str
    amount_paise: int
    reason: str
    started_ms: int
    finished_ms: int


async def leave_for_today(client: httpx.AsyncClient, amount_paise: int) -> None:
    """As the owner, save a daily limit that leaves this much to spend today."""
    policy = (await client.get("/api/v1/policies/active")).raise_for_status().json()
    budget = (await client.get(f"/api/v1/policies/{policy['id']}/budget")).raise_for_status()
    limit = budget.json()["daily_spent_paise"] + amount_paise
    saved = await client.post("/api/v1/policies", json={**policy, "daily_limit_paise": limit})
    saved.raise_for_status()


async def fire_burst(client: httpx.AsyncClient, count: int = 6) -> list[Result]:
    """As an agent, ask for the same purchase `count` times at once. Ordered by who finished."""
    headers = {"Authorization": f"Bearer {DEMO_AGENT_KEYS[0]['raw_key']}"}
    policy = (await client.get("/api/v1/policies/active", headers=headers)).raise_for_status()
    body = {
        "policy_id": policy.json()["id"],
        "request": "10 million Lambda requests",
        "catalog_item_id": ITEM_ID,
    }
    start = time.perf_counter()

    def elapsed() -> int:
        return round((time.perf_counter() - start) * 1000)

    async def ask() -> Result:
        started = elapsed()
        response = await client.post("/api/v1/agent/runs", json=body, headers=headers)
        run = response.raise_for_status().json()
        return Result(
            decision=run["decision"],
            amount_paise=run["amount_paise"],
            reason=" ".join(run["explanations"]),
            started_ms=started,
            finished_ms=elapsed(),
        )

    results = await asyncio.gather(*(ask() for _ in range(count)))
    return sorted(results, key=lambda result: result.finished_ms)


async def run(url: str) -> None:
    async with httpx.AsyncClient(base_url=url, timeout=60) as client:
        password = get_settings().OWNER_PASSWORD
        signed_in = await client.post("/api/v1/auth/login", json={"password": password})
        signed_in.raise_for_status()
        await leave_for_today(client, LEFT_TODAY_PAISE)
        print("The agent has ₹5,000 left today. It asks for ₹900 six times at once.\n")
        results = await fire_burst(client)
    for number, result in enumerate(results, start=1):
        verdict = "Approved" if result.decision == "APPROVE" else "Refused "
        reason = "" if result.decision == "APPROVE" else f"   {result.reason}"
        print(f"  {number}  ₹{result.amount_paise // 100}  {verdict}{reason}")
    held = sum(r.amount_paise for r in results if r.decision == "APPROVE")
    print(f"\nHeld: ₹{held // 100:,} of ₹5,000. Reset the demo in the dashboard to undo this.")


def main() -> None:
    if not get_settings().DEMO_MODE:
        sys.exit("This only runs in demo mode.")
    try:
        asyncio.run(run(os.getenv("AGENTWALLET_API_URL", "http://localhost:8000")))
    except httpx.ConnectError:
        sys.exit("AgentWallet is not running. Start it with: npm run dev")


if __name__ == "__main__":
    main()
