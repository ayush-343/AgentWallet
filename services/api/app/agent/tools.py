"""
The four tools an agent has. The limits live here and in the policy engine, not in the prompt.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from app.agent.order import Order
from app.agent.purchasing import Checked, Purchasing, Submitted
from app.agent.search import search
from app.db.models import CatalogItem
from app.domain.enums import PolicyDecision, ReasonCode

TOOLS: list[dict[str, Any]] = [
    {
        "name": "search_catalog",
        "description": "Find items by words from their name or description. Returns up to 6.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "One to four words that name the kind of product",
                }
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "check_budget",
        "description": "See how much money is left, in total, today and in each category.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
            "additionalProperties": False,
        },
    },
    {
        "name": "check_purchase",
        "description": "See what the wallet would decide about an item, without buying it.",
        "parameters": {
            "type": "object",
            "properties": {"item_id": {"type": "string"}},
            "required": ["item_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "propose_purchase",
        "description": (
            "Ask the wallet to buy an item. Works once. The wallet approves it, denies it, or "
            "asks a person."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "item_id": {"type": "string"},
                "reason": {
                    "type": "string",
                    "description": "One sentence: why this item is what was asked for",
                },
            },
            "required": ["item_id", "reason"],
            "additionalProperties": False,
        },
    },
]

# A cheaper item or another seller can get past these. Nothing gets past a blocked category.
WORTH_ANOTHER_LOOK = {
    ReasonCode.PER_TX_LIMIT_EXCEEDED,
    ReasonCode.EXCEEDS_CATEGORY_ENVELOPE,
    ReasonCode.INSUFFICIENT_AVAILABLE_BUDGET,
    ReasonCode.DAILY_LIMIT_EXCEEDED,
    ReasonCode.MERCHANT_BLOCKED,
}


class ToolError(Exception):
    """The call was refused. The message goes back to the model."""


def inr(paise: int) -> int | float:
    return paise // 100 if paise % 100 == 0 else paise / 100


class Toolbox:
    """Runs the tools for one order, and remembers what came of it."""

    def __init__(
        self, purchasing: Purchasing, order: Order, known: Iterable[CatalogItem] = ()
    ) -> None:
        self.purchasing = purchasing
        self.order = order
        self.submitted: Submitted | None = None
        self.suggestion: Checked | None = None
        # Only these can be bought: a model sometimes makes up an id, or is told one.
        self._found = {item.id: item for item in known}
        self._empty_searches = 0
        self._can_suggest = False

    @property
    def is_finished(self) -> bool:
        """Whether nothing useful is left to do, so that the model need not be asked again."""
        if not self.submitted:
            return False
        return not self._can_suggest or self.suggestion is not None

    async def run(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        tools = {
            "search_catalog": self._search_catalog,
            "check_budget": self._check_budget,
            "check_purchase": self._check_purchase,
            "propose_purchase": self._propose_purchase,
        }
        try:
            if name not in tools:
                raise ToolError(f"There is no tool called {name}. Use one of: {', '.join(tools)}.")
            return await tools[name](arguments)
        except ToolError as err:
            return {"error": str(err)}

    async def _search_catalog(self, arguments: dict[str, Any]) -> dict[str, Any]:
        query = str(arguments.get("query") or "").strip()
        if not query:
            raise ToolError("Give a query: a few words that name the product.")
        found = search(await self.purchasing.items(), query)
        self._found |= {item.id: item for item in found}
        if not found:
            self._empty_searches += 1
            hint = "No item has these words. "
            if self._empty_searches == 1:
                return {"items": [], "hint": hint + "Try one other name for the product."}
            return {"items": [], "hint": hint + "Do not search again. Answer that nothing fits."}
        return {"items": [self._listing(item) for item in found]}

    def _listing(self, item: CatalogItem) -> dict[str, Any]:
        total = item.amount_paise * self.order.quantity
        listing = {
            "item_id": item.id,
            "name": item.name,
            "description": item.description,
            "seller": item.merchant_name,
            "price_inr": inr(item.amount_paise),
        }
        if self.order.quantity > 1:
            listing[f"price_for_{self.order.quantity}_inr"] = inr(total)
        if self.order.max_total_paise is not None:
            listing["within_price_limit"] = total <= self.order.max_total_paise
        return listing

    async def _check_budget(self, arguments: dict[str, Any]) -> dict[str, Any]:
        policy, balances = self.purchasing.policy, await self.purchasing.balances()
        return {
            "total_left_inr": inr(policy.total_limit_paise - balances.total_committed_paise),
            "today_left_inr": inr(policy.daily_limit_paise - balances.daily_spent_paise),
            "categories": {
                envelope.category_code: {
                    "left_inr": inr(
                        envelope.allocated_paise
                        - balances.get_category_committed_paise(envelope.category_code)
                    ),
                    "most_per_purchase_inr": inr(envelope.per_tx_limit_paise),
                    "approved_automatically_up_to_inr": inr(envelope.auto_approve_threshold_paise),
                }
                for envelope in policy.envelopes
                if envelope.is_active
            },
        }

    async def _check_purchase(self, arguments: dict[str, Any]) -> dict[str, Any]:
        checked = await self.purchasing.check(self._pick(arguments), self.order)
        if self.submitted and checked.decision != PolicyDecision.DENY:
            self.suggestion = checked
        return _verdict(checked)

    async def _propose_purchase(self, arguments: dict[str, Any]) -> dict[str, Any]:
        if self.submitted:
            raise ToolError(
                "One purchase per request, and it was already decided. You can use "
                "check_purchase to find an item that would be allowed, and name it."
            )
        item = self._pick(arguments)
        reason = str(arguments.get("reason") or "").strip()[:500] or f"Chosen for: {item.name}"
        self.submitted = await self.purchasing.submit(item, self.order, reason)
        verdict = _verdict(self.submitted)
        if self.submitted.decision == PolicyDecision.DENY and (
            set(self.submitted.result.reason_codes) <= WORTH_ANOTHER_LOOK
        ):
            allowed = await self._other_items_allowed(item)
            self._found |= {other.id: other for other in allowed}
            self._can_suggest = bool(allowed)
            verdict["other_items_allowed"] = [self._listing(other) for other in allowed]
        return verdict

    async def _other_items_allowed(self, denied: CatalogItem) -> list[CatalogItem]:
        """Matches for the same order that the policy would not deny."""
        most = self.order.max_total_paise
        return [
            item
            for item in search(await self.purchasing.items(), self.order.what)
            if item.id != denied.id
            and (most is None or item.amount_paise * self.order.quantity <= most)
            and (await self.purchasing.check(item, self.order)).decision != PolicyDecision.DENY
        ]

    def _pick(self, arguments: dict[str, Any]) -> CatalogItem:
        item_id = str(arguments.get("item_id") or "")
        item = self._found.get(item_id)
        if not item:
            raise ToolError(f"No search returned '{item_id}'. Use an item_id from search_catalog.")
        total, most = item.amount_paise * self.order.quantity, self.order.max_total_paise
        if most is not None and total > most:
            raise ToolError(
                f"{item.name} costs ₹{inr(total):,}. The request allows at most ₹{inr(most):,}."
            )
        return item


def _verdict(checked: Checked) -> dict[str, Any]:
    return {
        "item_id": checked.item.id,
        "item_name": checked.item.name,
        "quantity": checked.quantity,
        "total_inr": inr(checked.amount_paise),
        "decision": checked.decision.value,
        "reasons": checked.explanations,
    }
