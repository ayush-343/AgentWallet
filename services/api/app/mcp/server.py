"""
Lightweight Model Context Protocol (MCP) Server for AgentWallet.
Enables AI Agents (Claude Desktop, Cursor, LangChain, AutoGen) to connect, inspect budgets,
and spend safely within Category Envelope guardrails via standard JSON-RPC over stdio.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any

import httpx

AGENTWALLET_API_URL = os.getenv("AGENTWALLET_API_URL", "http://localhost:8000")
AGENTWALLET_API_KEY = os.getenv("AGENTWALLET_API_KEY", "agw_live_devops_secret_key_1234567890")

TOOLS = [
    {
        "name": "get_wallet_status",
        "description": (
            "Get current AgentWallet balances, active policy rules, and category envelope budgets."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "policy_id": {
                    "type": "string",
                    "description": "Optional specific policy ID. If omitted, uses active policy.",
                }
            },
        },
    },
    {
        "name": "check_budget_guardrails",
        "description": (
            "Simulate and dry-run policy evaluation to verify if a proposed purchase satisfies "
            "category envelopes, limits, and trust guardrails before initiating."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "amount_paise": {
                    "type": "integer",
                    "description": "Purchase amount in paise (e.g. 150000 for ₹1,500.00)",
                },
                "category": {
                    "type": "string",
                    "description": (
                        "Category code (e.g. cloud_compute, office_supplies, saas_subscriptions)"
                    ),
                },
                "item_name": {
                    "type": "string",
                    "description": "Description of item being purchased",
                },
            },
            "required": ["amount_paise", "category", "item_name"],
        },
    },
    {
        "name": "request_purchase",
        "description": (
            "Execute an autonomous procurement request through AgentWallet. Evaluates policy, "
            "allocates budget from envelope, and creates a Razorpay order if auto-approved."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "request": {
                    "type": "string",
                    "description": (
                        "Natural language procurement request "
                        "(e.g. 'Purchase EC2 Cloud Compute Credits')"
                    ),
                },
                "catalog_item_id": {
                    "type": "string",
                    "description": "Optional catalog item identifier (e.g. 'aws-compute-credit')",
                },
                "is_price_surge": {
                    "type": "boolean",
                    "description": (
                        "Flag if the agent detected a price surge that requires manager review"
                    ),
                    "default": False,
                },
            },
            "required": ["request"],
        },
    },
]


def _get_headers() -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if AGENTWALLET_API_KEY:
        headers["Authorization"] = f"Bearer {AGENTWALLET_API_KEY}"
    return headers


def handle_get_wallet_status(arguments: dict[str, Any]) -> dict[str, Any]:
    with httpx.Client(base_url=AGENTWALLET_API_URL, headers=_get_headers(), timeout=10.0) as client:
        pol_res = client.get("/api/v1/policies/active")
        if pol_res.status_code != 200:
            return {"error": "Failed to fetch active policy", "details": pol_res.text}
        policy = pol_res.json()
        policy_id = arguments.get("policy_id") or policy["id"]

        budget_res = client.get(f"/api/v1/policies/{policy_id}/budget")
        if budget_res.status_code != 200:
            return {"error": "Failed to fetch budget state", "details": budget_res.text}
        budget = budget_res.json()

        return {
            "policy_id": policy_id,
            "policy_name": policy.get("name"),
            "total_limit_inr": policy.get("total_limit_paise", 0) / 100,
            "available_inr": budget.get("available_budget_paise", 0) / 100,
            "reserved_inr": budget.get("total_reserved_paise", 0) / 100,
            "captured_inr": budget.get("total_captured_paise", 0) / 100,
            "category_envelopes": [
                {
                    "category": env.get("category_code"),
                    "name": env.get("name"),
                    "allocated_inr": env.get("allocated_paise", 0) / 100,
                    "available_inr": env.get("available_paise", 0) / 100,
                    "spent_inr": env.get("spent_paise", 0) / 100,
                    "per_tx_limit_inr": env.get("per_tx_limit_paise", 0) / 100,
                    "auto_approve_threshold_inr": env.get("auto_approve_threshold_paise", 0) / 100,
                }
                for env in budget.get("envelopes", [])
            ],
        }


def handle_check_budget_guardrails(arguments: dict[str, Any]) -> dict[str, Any]:
    with httpx.Client(base_url=AGENTWALLET_API_URL, headers=_get_headers(), timeout=10.0) as client:
        pol_res = client.get("/api/v1/policies/active")
        if pol_res.status_code != 200:
            return {"error": "Active policy not found"}
        policy = pol_res.json()
        policy_id = policy["id"]

        budget_res = client.get(f"/api/v1/policies/{policy_id}/budget")
        budget = budget_res.json() if budget_res.status_code == 200 else {}

        amount_paise = arguments["amount_paise"]
        category = arguments["category"].lower()

        # Check envelope availability
        envelope = next(
            (e for e in budget.get("envelopes", []) if e.get("category_code") == category), None
        )
        if envelope:
            available_env = envelope.get("available_paise", 0)
            if amount_paise > available_env:
                return {
                    "decision": "DENY",
                    "reason": (
                        f"Amount ₹{amount_paise / 100:.2f} exceeds envelope remaining "
                        f"available budget ₹{available_env / 100:.2f}"
                    ),
                    "envelope": envelope.get("name"),
                }

        return {
            "decision": "APPROVE",
            "details": f"Purchase of ₹{amount_paise / 100:.2f} is within budget guardrails.",
            "policy_id": policy_id,
        }


def handle_request_purchase(arguments: dict[str, Any]) -> dict[str, Any]:
    with httpx.Client(base_url=AGENTWALLET_API_URL, headers=_get_headers(), timeout=15.0) as client:
        pol_res = client.get("/api/v1/policies/active")
        if pol_res.status_code != 200:
            return {"error": "Active policy not found"}
        policy_id = pol_res.json()["id"]

        run_payload = {
            "policy_id": policy_id,
            "request": arguments["request"],
            "catalog_item_id": arguments.get("catalog_item_id"),
            "is_price_surge": arguments.get("is_price_surge", False),
        }
        res = client.post("/api/v1/agent/runs", json=run_payload)
        if res.status_code != 201:
            return {"error": "Failed to create agent run", "details": res.text}

        data = res.json()
        proposal_id = data["proposal_id"]

        result = {
            "run_id": data["run_id"],
            "proposal_id": proposal_id,
            "decision": data["decision"],
            "state": data["state"],
            "item_name": data["item_name"],
            "amount_inr": data["amount_paise"] / 100,
            "merchant_name": data["merchant_name"],
            "reason_codes": data["reason_codes"],
            "explanations": data["explanations"],
            "next_action": data["next_action"],
        }

        # If auto-approved, automatically initialize checkout session
        if data["decision"] == "APPROVE" and data["state"] == "APPROVED":
            checkout_res = client.post(f"/api/v1/proposals/{proposal_id}/checkout")
            if checkout_res.status_code == 200:
                cdata = checkout_res.json()
                result["checkout"] = {
                    "razorpay_order_id": cdata["razorpay_order_id"],
                    "amount_inr": cdata["amount_paise"] / 100,
                    "currency": cdata["currency"],
                    "status": cdata["status"],
                }

        return result


def process_json_rpc(message: dict[str, Any]) -> dict[str, Any] | None:
    msg_id = message.get("id")
    method = message.get("method")

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {"tools": TOOLS},
        }

    if method == "tools/call":
        params = message.get("params", {})
        tool_name = params.get("name")
        arguments = params.get("arguments", {})

        try:
            if tool_name == "get_wallet_status":
                res_content = handle_get_wallet_status(arguments)
            elif tool_name == "check_budget_guardrails":
                res_content = handle_check_budget_guardrails(arguments)
            elif tool_name == "request_purchase":
                res_content = handle_request_purchase(arguments)
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"},
                }

            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(res_content, indent=2)}]
                },
            }
        except Exception as err:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32000, "message": str(err)},
            }

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "AgentWallet-MCP", "version": "0.1.0"},
            },
        }

    # Unhandled notification or method
    if msg_id is not None:
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32601, "message": f"Method '{method}' not supported"},
        }
    return None


def main() -> None:
    """Run stdio JSON-RPC loop."""
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            resp = process_json_rpc(req)
            if resp:
                sys.stdout.write(json.dumps(resp) + "\n")
                sys.stdout.flush()
        except Exception as err:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {err}"},
            }
            sys.stdout.write(json.dumps(err_resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
