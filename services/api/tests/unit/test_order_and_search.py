"""
Reading a request into an order without a model, and finding items for it.
"""

import pytest

from app.agent.order import Order, parse_order
from app.agent.search import best_match, search
from app.db.models import CatalogItem
from seeds.catalog import DEMO_CATALOG_ITEMS

ITEMS = [CatalogItem(**item) for item in DEMO_CATALOG_ITEMS]


def ids(query: str, **options: int) -> list[str]:
    return [item.id for item in search(ITEMS, query, **options)]


@pytest.mark.parametrize(
    ("request_text", "expected"),
    [
        # The README demo and the dashboard's examples
        ("Buy A4 copier paper for the office", "paper-a4-ream"),
        ("Order an ergonomic office chair", "chair-ergonomic"),
        ("Order ergonomic mesh office chair", "chair-ergonomic"),
        ("Buy casino chips", "gambling-chips-100"),
        ("Buy a 4K monitor", "monitor-4k-pro"),
        ("Provision AWS EC2 compute instances for model training workloads", "aws-compute-credit"),
        ("Procure OpenAI API model inference credits for production service", "openai-api-credits"),
        ("Reserve burst GPU capacity for tonight's training job", "aws-gpu-burst"),
        ("Order HP multi-purpose printing paper for office operations", "paper-a4-ream"),
        ("Buy VIP casino poker chips set for gaming night", "gambling-chips-100"),
        # "API credits" used to mean OpenAI, whatever came before it
        ("Anthropic API credits", "anthropic-claude-quota"),
        # "better" contains "bet", which used to buy casino chips
        ("Get a better desk lamp", None),
        ("Book flights to Goa", None),
        ("", None),
    ],
)
def test_the_offline_matcher_finds_the_item(request_text: str, expected: str | None) -> None:
    match = best_match(ITEMS, parse_order(request_text).what)
    assert (match.id if match else None) == expected


def test_search_ranks_the_closest_item_first_and_stops_at_the_limit() -> None:
    assert ids("standing desk")[:2] == ["desk-standing", "desk-riser"]
    assert len(ids("AWS", limit=3)) == 3


def test_search_leaves_out_items_over_a_price() -> None:
    assert ids("monitor", max_price_paise=500000) == ["monitor-22-fhd"]


def test_search_finds_a_plural_and_a_seller() -> None:
    assert ids("markers")[0] == "markers-whiteboard-8"
    assert "keyboard-magic" in ids("Apple")


@pytest.mark.parametrize(
    ("request_text", "quantity", "total_paise"),
    [
        ("Buy 3 boxes of A4 paper", 3, None),
        ("Buy three boxes of A4 paper", 3, None),
        ("Buy a dozen whiteboard markers", 12, None),
        ("Buy 3 boxes of A4 paper, under ₹3,000 total", 3, 300000),
        ("3 boxes of pens, less than Rs 500 each", 3, 150000),
        ("A chair for no more than 5000 rupees", 1, 500000),
        ("Two webcams, max INR 6,000", 2, 600000),
        ("A headset under 4k", 1, 400000),
        # Numbers that describe the item are not quantities
        ("Buy a 4K monitor", 1, None),
        ("Buy A4 copier paper", 1, None),
        ("Buy a 22-inch monitor", 1, None),
        ("1 TB portable SSD", 1, None),
        ("A first aid kit for 25 people", 1, None),
    ],
)
def test_quantity_and_price_limit_are_read(
    request_text: str, quantity: int, total_paise: int | None
) -> None:
    order = parse_order(request_text)
    assert (order.quantity, order.max_total_paise) == (quantity, total_paise)


@pytest.mark.parametrize(
    ("request_text", "ask_first"),
    [
        ("Order printer paper, but ask me first", True),
        ("Order printer paper and let a human review it", True),
        ("Check with me before buying a chair", True),
        ("Order printer paper", False),
        ("Buy paper for the review meeting", False),
    ],
)
def test_a_request_for_review_is_read(request_text: str, ask_first: bool) -> None:
    assert parse_order(request_text).ask_first is ask_first


def test_an_order_from_a_model_is_checked() -> None:
    fields = {"what": "paper", "price_limit_inr": None, "limit_is_per_item": False}
    for quantity in (0, -2, 5000):
        with pytest.raises(ValueError):
            Order(**fields, quantity=quantity, ask_first=False)
