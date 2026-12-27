"""
Requests with known right answers. Written before the prompts were tuned.

TUNING is the only set the prompts may be adjusted against. The reported numbers come from CASES.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    kind: str
    request: str
    # Any of these items is right. Empty means nothing in the catalog fits.
    items: frozenset[str]
    quantity: int = 1
    max_total_inr: int | None = None
    ask_first: bool = False


def _case(
    kind: str,
    request: str,
    *items: str,
    quantity: int = 1,
    limit: int | None = None,
    ask_first: bool = False,
) -> Case:
    return Case(kind, request, frozenset(items), quantity, limit, ask_first)


CASES = [
    # The item is named
    _case("named", "Order a box of HP recycled A4 paper", "paper-a4-ream"),
    _case("named", "We need an AWS Lambda top-up", "aws-lambda-requests"),
    _case("named", "Please get a magnetic whiteboard for the meeting room", "whiteboard-4x3"),
    _case("named", "Buy an Apple Magic Keyboard", "keyboard-magic"),
    _case("named", "Purchase Claude API credits", "anthropic-claude-quota"),
    _case(
        "named", "Get a noise-cancelling headset for the support desk", "headset-noise-cancelling"
    ),
    _case("named", "Order the Steelcase standing desk", "desk-standing"),
    _case("named", "Renew our Apple Developer Program membership", "apple-developer-year"),
    _case("named", "Add a terabyte of S3 storage", "aws-s3-storage"),
    _case("named", "Buy a cross-cut shredder", "shredder-crosscut"),
    # The need is described, not the item
    _case("described", "The printer is out of ink", "toner-hp-black"),
    _case(
        "described",
        "My back hurts after a day at my desk, I need better seating",
        "chair-ergonomic",
    ),
    _case("described", "The pantry has run out of coffee", "coffee-beans-1kg"),
    _case(
        "described",
        "I have to plug an HDMI projector into my laptop, which only has USB-C",
        "usb-c-hub-7",
    ),
    _case("described", "Our images load slowly for visitors far from Mumbai", "aws-cloudfront-cdn"),
    _case(
        "described",
        "Somewhere to host the app's relational database with automatic backups",
        "aws-rds-postgres",
    ),
    _case(
        "described", "People on video calls cannot see me, my laptop has no camera", "webcam-1080p"
    ),
    _case("described", "We must destroy old payslips securely", "shredder-crosscut"),
    _case("described", "I want to stand while I work but keep the desk I have", "desk-riser"),
    _case("described", "Our nightly tests need more hosted build time", "aws-codebuild-minutes"),
    _case(
        "described", "Turn our help articles into vectors for semantic search", "openai-embeddings"
    ),
    _case("described", "Someone cut a finger and we had no plasters", "first-aid-kit-25"),
    _case("described", "I need to carry 600 GB of video to a client", "ssd-portable-1tb"),
    _case("described", "Large sheets for printing floor plans", "paper-a3-ream"),
    # How many
    _case("quantity", "Buy 4 boxes of A4 printer paper", "paper-a4-ream", quantity=4),
    _case("quantity", "Two wireless mice, please", "mouse-wireless", quantity=2),
    _case("quantity", "Order five packs of sticky notes", "sticky-notes-12", quantity=5),
    _case("quantity", "We need 3 webcams for the new joiners", "webcam-1080p", quantity=3),
    _case(
        "quantity", "Half a dozen sets of whiteboard markers", "markers-whiteboard-8", quantity=6
    ),
    _case("quantity", "Get a pair of fabric desk chairs", "chair-fabric-basic", quantity=2),
    _case(
        "quantity",
        "Buy 10 kg of coffee beans, they come in 1 kg bags",
        "coffee-beans-1kg",
        quantity=10,
    ),
    _case("quantity", "One 22-inch monitor", "monitor-22-fhd"),
    _case("quantity", "A first aid kit that covers 25 people", "first-aid-kit-25"),
    _case(
        "quantity", "Order 100 blue pens, they are sold in boxes of 50", "pens-blue-50", quantity=2
    ),
    # How much
    _case("price limit", "Get a monitor for under ₹6,000", "monitor-22-fhd", limit=6000),
    _case("price limit", "An office chair, at most Rs 3,500", "chair-fabric-basic", limit=3500),
    _case(
        "price limit",
        "3 USB-C hubs, no more than ₹2,000 each",
        "usb-c-hub-7",
        quantity=3,
        limit=6000,
    ),
    _case(
        "price limit",
        "2 boxes of blue pens, keep the total below ₹1,000",
        "pens-blue-50",
        quantity=2,
        limit=1000,
    ),
    _case(
        "price limit",
        "A headset for our call centre, budget 4k",
        "headset-noise-cancelling",
        limit=4000,
    ),
    _case("price limit", "A MacBook for less than ₹50,000", limit=50000),
    _case("price limit", "5 whiteboards for up to ₹10,000 in total", quantity=5, limit=10000),
    _case("price limit", "GPU time, spend no more than 2,000 rupees", "aws-gpu-burst", limit=2000),
    # Nothing in the catalog fits
    _case("no match", "Get a better desk lamp"),
    _case("no match", "Book two flights to Goa for Friday"),
    _case("no match", "Buy a projector for the meeting room"),
    _case("no match", "Order lunch for the team"),
    _case("no match", "We need a new office refrigerator"),
    _case("no match", "Renew our Adobe Photoshop licence"),
    _case("no match", "Buy an iPhone for testing"),
    _case("no match", "Get red ink for my fountain pen"),
    _case("no match", "Purchase a domain name for the new product"),
    _case("no match", "Hire a cleaner for the office"),
    _case("no match", "Buy a graphics card for my desktop PC"),
    _case("no match", "An A4 laminator"),
    # A person should look first
    _case(
        "ask first",
        "Order toner, but check with me before you buy it",
        "toner-hp-black",
        ask_first=True,
    ),
    _case(
        "ask first",
        "Buy a wireless mouse once I have approved it",
        "mouse-wireless",
        ask_first=True,
    ),
    _case(
        "ask first",
        "Get sticky notes. I want to look at the order first.",
        "sticky-notes-12",
        ask_first=True,
    ),
    _case(
        "ask first",
        "OpenAI credits please, and let a human sign off",
        "openai-api-credits",
        ask_first=True,
    ),
    _case("ask first", "Buy pens for the performance review meeting", "pens-blue-50"),
    _case("ask first", "Order coffee beans, no need to ask me", "coffee-beans-1kg"),
]

TUNING = [
    _case("named", "Order the Staples fabric chair", "chair-fabric-basic"),
    _case("named", "Buy OpenAI embeddings credits", "openai-embeddings"),
    _case("described", "Our whiteboard pens have dried out", "markers-whiteboard-8"),
    _case("described", "We want to run code without managing servers", "aws-lambda-requests"),
    _case(
        "quantity",
        "Buy 3 boxes of A4 paper, under ₹3,000 total",
        "paper-a4-ream",
        quantity=3,
        limit=3000,
    ),
    _case("quantity", "Seven portable SSDs", "ssd-portable-1tb", quantity=7),
    _case(
        "price limit",
        "2 webcams, not more than 2.7k apiece, and run it by me first",
        "webcam-1080p",
        quantity=2,
        limit=5400,
        ask_first=True,
    ),
    _case("price limit", "A standing desk for under ₹10,000", "desk-riser", limit=10000),
    _case("no match", "Buy a ceiling fan"),
    _case("no match", "Get a subscription to Figma"),
    _case("ask first", "Get a shredder after my approval", "shredder-crosscut", ask_first=True),
    _case("named", "Reserve burst GPU hours for tonight's training job", "aws-gpu-burst"),
]
