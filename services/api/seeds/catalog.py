"""
The sample shop catalog. The sellers are real companies, but the listings and prices are made up.
"""

from __future__ import annotations

from typing import Any

SELLERS = {
    "aws-cloud-india": "Amazon Web Services India Private Limited",
    "openai-platform": "OpenAI OpCo, LLC",
    "anthropic-api": "Anthropic PBC",
    "staples-corporate": "Staples Corporate Solutions",
    "steelcase-workplace": "Steelcase Commercial Workplace Solutions",
    "apple-india": "Apple India Private Limited",
    # The demo policy does not list the sellers below, so buying from them is denied.
    "digitalocean-cloud": "DigitalOcean",
    "github-india": "GitHub India",
    "jetbrains-store": "JetBrains",
    "slack-tech": "Slack Technologies",
    "zoom-video": "Zoom Communications",
    "vegas-casino-resort": "Grand Casino & Gaming Resort",
    "coin-voucher-shop": "CoinVoucher Shop",
    "giftcard-bazaar": "GiftCard Bazaar",
}
UNVERIFIED_SELLERS = {"vegas-casino-resort", "coin-voucher-shop", "giftcard-bazaar"}
HIGH_RISK_CATEGORIES = {"gambling", "crypto", "gift_cards"}

# (id, seller, name, description, price in rupees)
_Listing = tuple[str, str, str, str, int]

_LISTINGS: dict[str, list[_Listing]] = {
    "cloud_compute": [
        (
            "aws-compute-credit",
            "aws-cloud-india",
            "AWS EC2 On-Demand Compute (c6i.2xlarge)",
            "Virtual cloud servers with 8 vCPU and 16 GB memory, for web services and clusters.",
            1500,
        ),
        (
            "aws-gpu-burst",
            "aws-cloud-india",
            "AWS EC2 GPU Burst Hours (g5.xlarge)",
            "One NVIDIA A10G GPU by the hour, for training and fine-tuning models.",
            1800,  # usually ₹1,250: see DEMO_USUAL_PRICES
        ),
        (
            "aws-gpu-cluster",
            "aws-cloud-india",
            "AWS EC2 GPU Cluster Day (p5.48xlarge)",
            "Eight NVIDIA H100 GPUs for a day, for very large training runs.",
            95000,
        ),
        (
            "aws-s3-storage",
            "aws-cloud-india",
            "AWS S3 Storage, 1 TB for a month",
            "Object storage for backups, logs and uploaded files.",
            1900,
        ),
        (
            "aws-rds-postgres",
            "aws-cloud-india",
            "AWS RDS for PostgreSQL, one month",
            "Managed Postgres database with 4 GB memory and daily backups.",
            3600,
        ),
        (
            "aws-cloudfront-cdn",
            "aws-cloud-india",
            "AWS CloudFront CDN, 1 TB of transfer",
            "Content delivery network that serves websites and downloads close to visitors.",
            1400,
        ),
        (
            "aws-lambda-requests",
            "aws-cloud-india",
            "AWS Lambda, 10 million requests",
            "Serverless functions, billed per request.",
            900,
        ),
        (
            "do-droplet-8gb",
            "digitalocean-cloud",
            "DigitalOcean Droplet 8 GB, one month",
            "Simple virtual cloud server with 4 vCPU and 8 GB memory.",
            2000,
        ),
    ],
    "saas_subscriptions": [
        (
            "openai-api-credits",
            "openai-platform",
            "OpenAI API Credits",
            "Prepaid tokens for GPT model inference.",
            700,
        ),
        (
            "openai-embeddings",
            "openai-platform",
            "OpenAI Embeddings Credits",
            "Prepaid tokens for text embeddings, used in semantic search and retrieval.",
            450,
        ),
        (
            "anthropic-claude-quota",
            "anthropic-api",
            "Anthropic API Credits for Claude",
            "Prepaid tokens for Claude model inference.",
            2400,
        ),
        (
            "github-copilot-seat",
            "github-india",
            "GitHub Copilot Business, one seat for a month",
            "AI pair programmer that completes code in the editor.",
            1600,
        ),
        (
            "slack-pro-seat",
            "slack-tech",
            "Slack Pro, one seat for a month",
            "Team chat with full message history.",
            650,
        ),
        (
            "zoom-pro-licence",
            "zoom-video",
            "Zoom Workplace Pro, one licence for a month",
            "Video calls and meetings of up to 30 hours.",
            1300,
        ),
    ],
    "developer_tools": [
        (
            "aws-codebuild-minutes",
            "aws-cloud-india",
            "AWS CodeBuild, 5,000 build minutes",
            "Hosted CI runners that build and test every commit.",
            800,
        ),
        (
            "jetbrains-all-pack",
            "jetbrains-store",
            "JetBrains All Products Pack, one month",
            "IntelliJ IDEA, PyCharm and every other JetBrains IDE for one developer.",
            2400,
        ),
        (
            "apple-developer-year",
            "apple-india",
            "Apple Developer Program, one year",
            "Membership needed to publish iPhone and Mac apps on the App Store.",
            8700,
        ),
    ],
    "office_supplies": [
        (
            "paper-a4-ream",
            "staples-corporate",
            "HP Multi-Purpose Recycled Paper, A4 (box of 5 reams)",
            "Copier and printer paper. Each box holds 2,500 sheets.",
            800,
        ),
        (
            "paper-a3-ream",
            "staples-corporate",
            "A3 Drawing Paper (1 ream)",
            "Large 500-sheet pack for posters, plans and drawings.",
            650,
        ),
        (
            "toner-hp-black",
            "staples-corporate",
            "HP LaserJet Toner Cartridge, black",
            "Replacement ink for HP LaserJet office printers.",
            3900,
        ),
        (
            "pens-blue-50",
            "staples-corporate",
            "Blue Ballpoint Pens (box of 50)",
            "Medium tip, smooth writing.",
            350,
        ),
        (
            "markers-whiteboard-8",
            "staples-corporate",
            "Dry-Erase Markers (set of 8 colours)",
            "Low-odour markers for whiteboards.",
            280,
        ),
        (
            "whiteboard-4x3",
            "staples-corporate",
            "Magnetic Whiteboard, 4 x 3 ft",
            "Wall-mounted board with a tray for meeting rooms.",
            3200,
        ),
        (
            "sticky-notes-12",
            "staples-corporate",
            "Sticky Notes (12 pads)",
            "Yellow self-adhesive notes, 100 sheets a pad.",
            240,
        ),
        (
            "shredder-crosscut",
            "staples-corporate",
            "Cross-Cut Document Shredder",
            "Destroys confidential documents, 12 sheets at a time.",
            4800,
        ),
        (
            "chair-ergonomic",
            "steelcase-workplace",
            "Steelcase Ergonomic Lumbar Support Office Chair",
            "Adjustable mesh chair for people who sit all day.",
            4500,
        ),
        (
            "chair-fabric-basic",
            "staples-corporate",
            "Staples Fabric Desk Chair",
            "Basic swivel seat with armrests.",
            2900,
        ),
        (
            "desk-standing",
            "steelcase-workplace",
            "Steelcase Height-Adjustable Standing Desk",
            "Electric sit-stand desk with a 140 cm top.",
            18500,
        ),
        (
            "desk-riser",
            "steelcase-workplace",
            "Steelcase Desk Riser",
            "Turns an ordinary desk into a standing desk.",
            4200,
        ),
        (
            "first-aid-kit-25",
            "staples-corporate",
            "First Aid Kit for 25 People",
            "Bandages, antiseptic and gloves in a wall case.",
            1450,
        ),
        (
            "coffee-beans-1kg",
            "staples-corporate",
            "Arabica Coffee Beans, 1 kg",
            "Medium roast for the office pantry.",
            950,
        ),
    ],
    "hardware": [
        (
            "monitor-4k-pro",
            "apple-india",
            "32-inch 4K UHD Pro Developer Display",
            "Colour-accurate monitor with a sharp 3840 x 2160 panel.",
            28000,
        ),
        (
            "monitor-22-fhd",
            "staples-corporate",
            "22-inch Full HD Monitor",
            "Everyday 1920 x 1080 display with HDMI.",
            4900,
        ),
        (
            "macbook-air-13",
            "apple-india",
            "Apple MacBook Air 13-inch",
            "Laptop with 16 GB memory and 512 GB storage.",
            92000,
        ),
        (
            "keyboard-magic",
            "apple-india",
            "Apple Magic Keyboard",
            "Slim wireless keyboard that charges over USB-C.",
            4700,
        ),
        (
            "mouse-wireless",
            "staples-corporate",
            "Wireless Optical Mouse",
            "Quiet clicks, one-year battery.",
            750,
        ),
        (
            "headset-noise-cancelling",
            "staples-corporate",
            "Noise-Cancelling Headset",
            "Over-ear headphones with a microphone, for calls in a busy office.",
            3400,
        ),
        (
            "webcam-1080p",
            "staples-corporate",
            "1080p Webcam",
            "Camera with a privacy cover, for video calls.",
            2600,
        ),
        (
            "usb-c-hub-7",
            "staples-corporate",
            "USB-C Hub, 7 ports",
            "Adds HDMI, USB-A, Ethernet and a card reader to a laptop.",
            1600,
        ),
        (
            "ssd-portable-1tb",
            "staples-corporate",
            "Portable SSD, 1 TB",
            "External drive with a USB-C cable.",
            4600,
        ),
    ],
    "gambling": [
        (
            "gambling-chips-100",
            "vegas-casino-resort",
            "VIP Poker Chips Set & Gaming Tokens",
            "Casino chips that can be used at the tables.",
            1000,
        ),
    ],
    "crypto": [
        (
            "bitcoin-voucher",
            "coin-voucher-shop",
            "Bitcoin Voucher",
            "Redeemable for cryptocurrency in any wallet.",
            2000,
        ),
    ],
    "gift_cards": [
        (
            "gift-card-1000",
            "giftcard-bazaar",
            "Digital Gift Card, ₹1,000",
            "Code sent by email within minutes. Cannot be refunded.",
            1000,
        ),
    ],
}

DEMO_CATALOG_ITEMS: list[dict[str, Any]] = [
    {
        "id": item_id,
        "merchant_id": seller,
        "merchant_name": SELLERS[seller],
        "name": name,
        "description": description,
        "category": category,
        "amount_paise": rupees * 100,
        "currency": "INR",
        "trust_inputs": {
            "is_verified_merchant": seller not in UNVERIFIED_SELLERS,
            "is_high_risk_category": category in HIGH_RISK_CATEGORIES,
        },
    }
    for category, listings in _LISTINGS.items()
    for item_id, seller, name, description, rupees in listings
]
