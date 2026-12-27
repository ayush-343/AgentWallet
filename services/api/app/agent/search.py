"""
Catalog search by words. Rare words count for more, and so do words in an item's name.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from math import log

from app.db.models import CatalogItem

NAME_WEIGHT = 3
# The share of a request that an item must cover before the offline matcher will buy it.
MIN_COVERAGE = 0.35

# fmt: off
STOP_WORDS = {
    "a", "an", "and", "any", "are", "at", "be", "buy", "can", "for", "from", "get", "i", "in",
    "is", "it", "me", "my", "need", "new", "of", "on", "or", "order", "our", "please",
    "procure", "provision", "purchase", "reserve", "some", "that", "the", "this", "to", "us",
    "want", "we", "with", "you", "your",
}
# fmt: on


def words(text: str) -> set[str]:
    """Lowercase words without plurals, so "boxes" finds "box"."""
    found = set()
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if len(word) < 2 or word in STOP_WORDS:
            continue
        if word.endswith(("xes", "ches", "shes")):
            word = word[:-2]
        elif len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        found.add(word)
    return found


def _rank(items: Sequence[CatalogItem], query: str) -> list[tuple[float, float, CatalogItem]]:
    """(score, share of the query covered, item) for every item that shares a word with it."""
    wanted = words(query)
    names = {item.id: words(item.name) for item in items}
    texts = {
        item.id: names[item.id] | words(f"{item.description or ''} {item.merchant_name}")
        for item in items
    }
    seen_in = Counter(word for text in texts.values() for word in text)
    # A word that no item has is as telling as the rarest one that some item has.
    value = {word: log(1 + len(items) / (seen_in[word] or 1)) for word in wanted}
    total = sum(value.values())

    ranked = []
    for item in items:
        shared = wanted & texts[item.id]
        if shared:
            score = sum(
                value[word] * (NAME_WEIGHT if word in names[item.id] else 1) for word in shared
            )
            ranked.append((score, sum(value[word] for word in shared) / total, item))
    return sorted(ranked, key=lambda row: (-row[0], row[2].amount_paise, row[2].id))


def search(
    items: Sequence[CatalogItem],
    query: str,
    max_price_paise: int | None = None,
    limit: int = 6,
) -> list[CatalogItem]:
    found = [item for _, _, item in _rank(items, query)]
    if max_price_paise is not None:
        found = [item for item in found if item.amount_paise <= max_price_paise]
    return found[:limit]


def best_match(items: Sequence[CatalogItem], query: str) -> CatalogItem | None:
    """The top result, or None if it covers too little of the request to be what was meant."""
    ranked = _rank(items, query)
    if not ranked or ranked[0][1] < MIN_COVERAGE:
        return None
    return ranked[0][2]
