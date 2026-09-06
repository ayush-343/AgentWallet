# 🛡️ AgentWallet

<div align="center">

### **The Zero-Trust Financial Control Plane & Policy Firewall for Autonomous AI Agents**

[![Razorpay AI Buildathon](https://img.shields.io/badge/Razorpay%20AI%20Buildathon-Track%2001%3A%20AI%20Growth%20%26%20Agentic%20Commerce-blue?style=for-the-badge&logo=target)](https://github.com/ayush-343/AgentWallet)
[![Razorpay Test Mode](https://img.shields.io/badge/Razorpay-Standard%20Checkout%20(Test%20Mode)-0C2340?style=for-the-badge&logo=razorpay&logoColor=3395FF)](https://razorpay.com)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111%2B-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Next.js 14](https://img.shields.io/badge/Next.js-14%20App%20Router-000000?style=for-the-badge&logo=next.js&logoColor=white)](https://nextjs.org)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20(Row--Level%20Locks)-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org)
[![Test Suite](https://img.shields.io/badge/Pytest-57%20Passed%20(100%25%20Core)-brightgreen?style=for-the-badge&logo=pytest&logoColor=white)](https://pytest.org)
[![License](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

<br />

**Enabling AI agents to procure goods and services autonomously with purpose-bound spending authority, deterministic code-level guardrails, and tamper-proof Razorpay checkout—without ever exposing corporate cards or payment credentials.**

[Features](#-key-capabilities) • [Architecture](#-system-architecture) • [Buildathon Alignment](#-razorpay-ai-buildathon-track-01-alignment) • [Live Demo Scenarios](#-interactive-demo-scenarios) • [Quick Start](#-quick-start--installation) • [Agent Integration](#-agent-integration--examples) • [Pitch Deck](#-presentation--pitch-deck)

</div>

---

## 📸 System Architecture & Overview

<div align="center">
  <img src="architecture_diagram.jpg" alt="AgentWallet System Architecture" width="950" style="border-radius: 12px; box-shadow: 0 8px 30px rgba(0,0,0,0.12);" />
</div>

---

## ⚡ The Problem: The Autonomous Agent Dilemma

As AI agents (DevOps bots, cloud resource managers, browser automation agents, and LLM assistants) advance from advisory tasks to real-world execution, they inevitably need to **spend money**: purchasing software licenses, paying for API credits, buying office inventory, or reserving cloud compute.

Today, teams face an unacceptable choice:

| Direct Access (Fatal Security Risk) | Manual Approvals (Kills Agent Autonomy) |
| :--- | :--- |
| ❌ Handing agents corporate credit cards or unrestricted API tokens | ❌ Pinging human managers for every ₹50 micro-transaction |
| ❌ **Runaway Spending**: Infinite recursive loops depleting corporate bank accounts in minutes | ❌ Creates crippling operational bottlenecks; defeats autonomous workflows |
| ❌ **Prompt Injection & Jailbreaks**: Adversaries manipulating agent context into buying unauthorized assets | ❌ Humans experience approval fatigue and blindly approve batches |
| ❌ **Credential Exfiltration**: Bot memory or log leaks exposing raw payment instruments | ❌ Zero real-time programmatic enforcement before spend happens |
| ❌ **Zero Forensic Trail**: Natural-language reasoning disconnected from payment receipts | ❌ Fragmented accounting and compliance nightmares |

---

## 💡 The Solution: AgentWallet

**AgentWallet acts as a zero-trust financial policy firewall and control plane between autonomous AI agents and financial payment gateways like Razorpay.**

Instead of storing value or handing agents payment instruments:
1. **Delegated Authority, Not Stored Value**: Agents possess narrowly scoped, purpose-bound spending authority.
2. **Deterministic Code-Level Guardrails**: Financial rules are evaluated strictly in deterministic Python code (`evaluator.py`), **never left to probabilistic LLM judgment**.
3. **Atomic Dual-Ledger Service**: Backed by PostgreSQL row-level locks (`SELECT FOR UPDATE`), guaranteeing zero race conditions between concurrent agents:
   $$\text{Available Budget} = \text{Total Limit} - (\text{Captured Spend} + \text{Active Reservations})$$
4. **Human-in-the-Loop Step-Up Queue**: Edge cases, unusual merchant categories, or requests exceeding auto-approval thresholds automatically escalate to an approval dashboard.
5. **Tamper-Proof Razorpay Settlement**: Generates cryptographically verified Razorpay Orders (`order_*`) on the backend and enforces HMAC-SHA256 signature verification upon checkout.
6. **Immutable Forensic Audit Trail**: Logs every prompt, LLM reasoning trace, policy check, state transition, and payment receipt chronologically.

---

## 🏆 Razorpay AI Buildathon: Track 01 Alignment

AgentWallet is purpose-engineered for **Track 01 — AI Growth & Agentic Commerce**:
> *"Build an agent that makes a merchant transactable by an AI buyer end to end. The bar: Every money action explainable, bounded and gated. Show the audit trail and one failure handled gracefully."*

Here is how AgentWallet directly hits every single judging criterion:

```
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│                           RAZORPAY AI BUILDATHON EVALUATION MATRIX                             │
├──────────────────────────────────────┬─────────────────────────────────────────────────────────┤
│ Buildathon Evaluation Bar            │ AgentWallet Production Implementation                   │
├──────────────────────────────────────┼─────────────────────────────────────────────────────────┤
│ 1. "Every money action explainable"  │ ✅ Granular policy evaluation tree with deterministic    │
│                                      │    reason codes (e.g., POLICY_CATEGORY_ALLOWED,          │
│                                      │    AMOUNT_WITHIN_LIMIT, EXCEEDS_AUTO_APPROVAL)           │
├──────────────────────────────────────┼─────────────────────────────────────────────────────────┤
│ 2. "Bounded and gated"               │ ✅ Multi-tier envelopes: Total budgets, per-tx caps,     │
│                                      │    daily velocity limits, and auto-approval thresholds   │
├──────────────────────────────────────┼─────────────────────────────────────────────────────────┤
│ 3. "Show the audit trail"            │ ✅ Immutable, chronological event-sourced audit log     │
│                                      │    capturing intent, policy decisions, and signatures   │
├──────────────────────────────────────┼─────────────────────────────────────────────────────────┤
│ 4. "One failure handled gracefully"  │ ✅ Blocked categories (e.g., Gambling) & budget overflows│
│                                      │    fail closed (DENY) with 0 funds reserved & trace     │
├──────────────────────────────────────┼─────────────────────────────────────────────────────────┤
│ 5. "Agent-to-agent commerce"         │ ✅ External agents interact seamlessly via REST API     │
│                                      │    and scoped API tokens with purpose-bound policies    │
├──────────────────────────────────────┼─────────────────────────────────────────────────────────┤
│ 6. "Uses Razorpay test-mode APIs"    │ ✅ Server-side Orders API, Standard Checkout modal      │
│                                      │    (checkout.js), and HMAC-SHA256 signature validation  │
└──────────────────────────────────────┴─────────────────────────────────────────────────────────┘
```

---

## 🚀 Key Capabilities

### 1. Deterministic Policy Engine
- **Hierarchical Spending Envelopes**: Set department/project-level limits alongside granular category allocations (e.g., Office Supplies: ₹2,000 auto-approval, ₹5,000 cap).
- **Merchant Allowlists & Blocklists**: Restrict agents to verified vendors; block high-risk categories automatically.
- **Dynamic Trust & Risk Scoring**: Scores each transaction (0–100) based on amount deviation, velocity, merchant reputation, and frequency.

### 2. Atomic Dual-Ledger Service
- **Two-Phase Commit for Agent Spend**:
  1. *Reservation Phase*: Atomically reserves budget upon policy approval to prevent concurrent agent overspending.
  2. *Capture Phase*: Converts reservation to settled spend upon verified payment completion.
  3. *Release Phase*: Automatically releases reservations if payment fails or expires.
- **Concurrency Protection**: Uses database row-level locking (`SELECT FOR UPDATE`) to eliminate double-spend race conditions.

### 3. Human-in-the-Loop Governance
- High-value transactions or unusual spending triggers an escalation to `PENDING_APPROVAL`.
- Approvers can review the agent's natural-language reasoning, catalog facts, and risk score before approving or rejecting.

### 4. Seamless Razorpay Integration
- Server-side Razorpay Order generation ensures agents cannot manipulate order amounts or currencies.
- Razorpay Standard Checkout (`checkout.js`) handles the payment flow in Test Mode.
- Backend validates payment authenticity using `hmac.new(secret, message, hashlib.sha256)`.

### 5. Scoped Agent API Tokens
- Issue granular API tokens (`agt_live_...`) for autonomous background bots.
- Bind keys directly to specific policy IDs and rate limits.
- Revoke compromised agent keys instantly with zero impact on human credentials.

---

## 🔄 Transaction Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor Agent as Autonomous AI Agent
    participant API as AgentWallet API (FastAPI)
    participant Policy as Policy Engine (Deterministic)
    participant Ledger as Dual-Ledger (PostgreSQL)
    actor Human as Human Approver
    participant Razorpay as Razorpay Gateway (Test Mode)

    Agent->>API: POST /api/v1/agent/runs (Intent / SKU / Price)
    API->>Policy: Evaluate Request (Category, Velocity, Envelopes)
    
    alt Policy Denied (e.g. Blocked Category or Over-Budget)
        Policy-->>API: DENY (Violation Reason Codes)
        API-->>Agent: 403 Forbidden (Detailed Explainability Payload)
    else Exceeds Auto-Approval Threshold
        Policy-->>API: REQUIRE_APPROVAL
        API->>Ledger: Create PENDING Proposal (0 Reserved)
        API-->>Human: Escalate to Review Dashboard
        Human->>API: POST /api/v1/proposals/{id}/approve
        API->>Ledger: Atomically Reserve Funds (SELECT FOR UPDATE)
    else Within Auto-Approval Bounds
        Policy-->>API: APPROVE
        API->>Ledger: Atomically Reserve Funds (SELECT FOR UPDATE)
    end

    API->>Razorpay: POST /v1/orders (Server-side Order Creation)
    Razorpay-->>API: order_id (e.g. order_Nx82yZ...)
    API-->>Agent: Proposal Approved + Razorpay Order Ready

    Agent->>Razorpay: Launch Standard Checkout (checkout.js)
    Razorpay-->>Agent: Payment Completed (payment_id, signature)
    Agent->>API: POST /api/v1/payments/verify (payment_id, signature)
    API->>API: HMAC-SHA256 Signature Verification
    API->>Ledger: Capture Reservation -> Settled Spend
    API->>API: Append Immutable Audit Record
    API-->>Agent: Transaction Confirmed & Settled
```

---

## 🧪 Interactive Demo Scenarios

The web dashboard comes pre-configured with 4 instant demo presets demonstrating the full safety spectrum:

| # | Preset Scenario | Amount | Policy Decision | Ledger Action | Result |
|---|:---|:---:|:---:|:---:|:---|
| **1** | **📄 A4 Copier Paper**<br>*(Office Supplies)* | ₹800 | `APPROVE`<br>(Trust Score: 100/100) | ₹800 Reserved | **Auto-Approved:** Immediate order creation & Razorpay checkout. |
| **2** | **🪑 Ergonomic Chair**<br>*(Office Supplies)* | ₹4,500 | `REQUIRE_APPROVAL`<br>(Exceeds ₹2,000 threshold) | Held Pending Review | **Human Escalation:** Escalates to dashboard; unlocks checkout upon manager 1-click approval. |
| **3** | **🎰 Casino Chips**<br>*(Prohibited Category)* | ₹1,000 | `DENY`<br>(Category Blocked) | Zero Reserved | **Graceful Failure:** Deterministically blocked; zero budget committed; error trace logged. |
| **4** | **🖥️ 4K UHD Display**<br>*(Hardware)* | ₹28,000 | `DENY`<br>(Exceeds ₹5,000 total limit) | Zero Reserved | **Budget Guard:** Hard cap enforced; failure logged to chronological audit trail. |

> 💡 **Demo Reset:** Click **"Reset Demo State"** in the top navigation or call `POST /api/v1/demo/reset` at any time to instantly restore the pristine ₹5,000 demo budget.

---

## 💻 Tech Stack

### Frontend (`apps/web`)
- **Framework**: Next.js 14 (App Router)
- **State & Data Fetching**: TanStack React Query v5
- **Styling**: Tailwind CSS & Lucide Icons
- **Checkout**: Razorpay Standard Checkout SDK (`checkout.js`)

### Backend (`services/api`)
- **Framework**: FastAPI (Python 3.12+)
- **Validation**: Pydantic v2 & Pydantic Settings
- **ORM & Database**: SQLAlchemy 2 (Async), PostgreSQL 16
- **Migrations**: Alembic
- **Testing & Quality**: Pytest, Pytest-Asyncio, Ruff, Mypy (Strict)

### Infrastructure & Deployment (`infra/`)
- **Containers**: Multi-stage Dockerfiles for Next.js & FastAPI
- **Orchestration**: Docker Compose with PostgreSQL 16 & Redis 7
- **CI/CD**: GitHub Actions workflow (`.github/workflows/ci.yml`)

---

## ⚡ Quick Start & Installation

### Option 1: Run with Docker Compose (Recommended)

Clone the repository and spin up all services (Postgres, API, Web) in seconds:

```bash
git clone https://github.com/ayush-343/AgentWallet.git
cd AgentWallet

# Copy environment variables
cp .env.example .env

# Start all services
docker compose -f infra/docker-compose.yml up --build
```

- **Next.js Web Dashboard**: [http://localhost:3000](http://localhost:3000)
- **FastAPI Documentation**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **API Health Check**: [http://localhost:8000/healthz](http://localhost:8000/healthz)

---

### Option 2: Local Development Setup

#### 1. Backend Setup (Python 3.12+)

```bash
cd services/api

# Create virtual environment with uv
uv venv && source .venv/bin/activate

# Install dependencies in editable mode
uv pip install -e ".[dev]"

# Run database migrations and seed demo data
uv run python seeds/seed_demo.py

# Run the full test suite (57 tests)
uv run pytest -v

# Start the FastAPI server
uv run uvicorn app.main:app --reload --port 8000
```

#### 2. Frontend Setup (Node.js 20+)

```bash
cd apps/web

# Install dependencies
npm install

# Run type check and lint
npm run type-check
npm run lint

# Start Next.js development server
npm run dev
```

Visit [http://localhost:3000](http://localhost:3000) to open the interactive dashboard.

---

## 🤖 Agent Integration & Examples

AgentWallet provides drop-in integrations for autonomous scripts and LLMs. Check the [`examples/`](examples/) directory for working implementations:

- [`examples/autonomous_agent.py`](examples/autonomous_agent.py): Standard REST-based agent loop.
- [`examples/gemini_autonomous_agent.py`](examples/gemini_autonomous_agent.py): Autonomous procurement agent using Google Gemini.
- [`examples/browser_procurement_agent.py`](examples/browser_procurement_agent.py): Browser-use autonomous purchasing bot.

### Quick Example: Agent Submitting a Procurement Proposal

```python
import httpx

AGENT_TOKEN = "agt_live_sample_token_office_bot"
BASE_URL = "http://localhost:8000/api/v1"

headers = {
    "Authorization": f"Bearer {AGENT_TOKEN}",
    "Content-Type": "application/json"
}

# 1. Submit purchase intent
payload = {
    "agent_name": "DevOpsProcureBot",
    "prompt": "Purchase 2 packs of A4 copier paper for office printing",
    "item_name": "A4 Copier Paper",
    "category": "Office supplies",
    "amount": 800.00,
    "currency": "INR",
    "merchant": "OfficeSupplyCo"
}

response = httpx.post(f"{BASE_URL}/agent/runs", json=payload, headers=headers)
run = response.json()

print(f"Decision: {run['decision']}")       # APPROVE
print(f"Proposal ID: {run['proposal_id']}") # e.g. prop_01H...
print(f"Trust Score: {run['trust_score']}") # 100/100

# 2. If approved, generate Razorpay order
if run['decision'] == "APPROVE":
    checkout_res = httpx.post(
        f"{BASE_URL}/proposals/{run['proposal_id']}/checkout", 
        headers=headers
    )
    order_data = checkout_res.json()
    print(f"Razorpay Order ID: {order_data['razorpay_order_id']}")
```

---

## 🔒 Security & Governance Model

- **Zero Credential Exposure**: AI agents never touch raw card data, UPI PINs, netbanking credentials, or private Razorpay API secrets.
- **Fail-Closed by Design**: If an unhandled exception occurs, an external service times out, or payload validation fails, the policy engine defaults strictly to `DENY`.
- **HMAC-SHA256 Cryptographic Verification**: Payments cannot be marked successful without valid cryptographic signature verification against Razorpay webhook and checkout responses.
- **Idempotency & Replay Defense**: Webhooks and payment verifications check database state transitions to eliminate double-processing or replay attacks.
- **Atomic Concurrency Protection**: Database row-level locks on budget ledger entries prevent race conditions from concurrent distributed agents.

---

## 📊 Presentation & Pitch Deck

- **Pitch Deck Presentation**: [AgentWallet_Presentation.pptx](AgentWallet_Presentation.pptx)
- **Interactive Slides**: [presentation_slides.html](presentation_slides.html)
- **Deck Generator**: [generate_pitch_deck.py](generate_pitch_deck.py)

---

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
