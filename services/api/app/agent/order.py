"""
What a request asks for. It is read once, before the agent sees any text written by a seller, so a
listing cannot change how many to buy or how much may be spent.
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field


class Order(BaseModel):
    what: str = Field(max_length=1000)
    quantity: int = Field(default=1, ge=1, le=1000)
    price_limit_inr: float | None = Field(default=None, gt=0)
    limit_is_per_item: bool = False
    ask_first: bool = False

    @property
    def max_total_paise(self) -> int | None:
        if self.price_limit_inr is None:
            return None
        return round(self.price_limit_inr * 100) * (self.quantity if self.limit_is_per_item else 1)


# What a model must answer with. Order checks the ranges afterwards.
ORDER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        # First, so that a small model settles on the number before it describes the item
        "quantity": {"type": "integer"},
        "what": {"type": "string"},
        "price_limit_inr": {"anyOf": [{"type": "number"}, {"type": "null"}]},
        "limit_is_per_item": {"type": "boolean"},
        "ask_first": {"type": "boolean"},
    },
    "required": ["quantity", "what", "price_limit_inr", "limit_is_per_item", "ask_first"],
    "additionalProperties": False,
}

# fmt: off
NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "dozen": 12, "a dozen": 12,
    "half a dozen": 6, "a couple of": 2, "a pair of": 2,
}
# fmt: on
# After one of these, the number describes the item: "1 TB drive", "kit for 25 people".
_MEASURES = (
    r"inch|inche?s|tb|gb|mb|ft|feet|cm|mm|kg|g|people|persons?|ports?|seats?|cores?|vcpus?"
    r"|hours?|days?|weeks?|months?|years?|million|thousand|lakhs?|k|x|percent|rupees|rs|inr"
)
_QUANTITY = re.compile(
    rf"(?<![\w.,-])(\d{{1,3}}|{'|'.join(sorted(NUMBER_WORDS, key=len, reverse=True))})"
    rf"\s+(?!(?:{_MEASURES})\b)[a-z]",
    re.IGNORECASE,
)
_PRICE_LIMIT = re.compile(
    r"(?:under|below|less than|no more than|not more than|at most|max(?:imum)?(?: of)?|up to"
    r"|within)"
    r"\s*(?P<currency>₹|rs\.?|inr)?\s*(?P<amount>\d[\d,]*(?:\.\d+)?)(?P<thousands>k\b)?"
    r"\s*(?P<unit>rupees|rs\b|inr\b)?\s*(?P<each>each|apiece|per\b)?",
    re.IGNORECASE,
)
_ASK_FIRST = re.compile(
    r"\b(ask|check with|confirm with|wait for) (me|us|my|our|a human|a person)\b"
    r"|\bhuman\b[^.]{0,20}\b(review|approv\w+|check)\b"
    r"|\b(needs?|get|after) (my|our|manual) (review|approval|ok)\b",
    re.IGNORECASE,
)


def asks_for_review(text: str) -> bool:
    return bool(_ASK_FIRST.search(text))


def parse_order(text: str) -> Order:
    """Read a request with patterns only. Used when no model is available."""
    price_limit = None
    per_item = False
    limit = _PRICE_LIMIT.search(text)
    if limit:
        amount = float(limit["amount"].replace(",", "")) * (1000 if limit["thousands"] else 1)
        # "up to 30 people" is not a price
        if amount > 0 and (limit["currency"] or limit["unit"] or limit["thousands"]):
            price_limit, per_item = amount, bool(limit["each"])
            text = text[: limit.start()] + text[limit.end() :]
    quantity = 1
    if found := _QUANTITY.search(text):
        word = found[1].lower()
        quantity = NUMBER_WORDS.get(word) or int(word) or 1
    return Order(
        what=text.strip(" ,."),
        quantity=quantity,
        price_limit_inr=price_limit,
        limit_is_per_item=per_item,
        ask_first=asks_for_review(text),
    )
