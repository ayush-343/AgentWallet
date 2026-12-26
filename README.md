# 🛡️ AgentWallet

<div align="center">

### **The Zero-Trust Financial Control Plane & Policy Firewall for Autonomous AI Agents**

[![Razorpay AI Buildathon](https://img.shields.io/badge/Razorpay%20AI%20Buildathon-Track%2001%3A%20AI%20Growth%20%26%20Agentic%20Commerce-blue?style=for-the-badge&logo=target)](https://github.com/ayush-343/AgentWallet)
[![Razorpay Test Mode](https://img.shields.io/badge/Razorpay-Standard%20Checkout%20(Test%20Mode)-0C2340?style=for-the-badge&logo=razorpay&logoColor=3395FF)](https://razorpay.com)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111%2B-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Next.js 16](https://img.shields.io/badge/Next.js-16%20App%20Router-000000?style=for-the-badge&logo=next.js&logoColor=white)](https://nextjs.org)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20(Row--Level%20Locks)-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org)
[![CI](https://img.shields.io/github/actions/workflow/status/ayush-343/AgentWallet/ci.yml?branch=main&style=for-the-badge&label=CI)](https://github.com/ayush-343/AgentWallet/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

<br />

**Enabling AI agents to procure goods and services autonomously with purpose-bound spending authority, deterministic code-level guardrails, and signature-verified Razorpay checkout—without ever exposing corporate cards or payment credentials.**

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
3. **Reserve-Then-Capture Ledger**: Money is held before checkout and captured after payment. PostgreSQL row locks make agents take turns, so parallel purchases cannot overspend ([tested with 12 at once](services/api/tests/integration/test_postgres_concurrency.py)):
   $$\text{Available Budget} = \text{Total Limit} - (\text{Captured Spend} + \text{Active Reservations})$$
4. **Human-in-the-Loop Step-Up Queue**: Requests above the auto-approval threshold, from new merchants, or with a low trust score go to an approval dashboard.
5. **Verified Razorpay Settlement**: Creates Razorpay Orders (`order_*`) on the backend and enforces HMAC-SHA256 signature verification upon checkout.
6. **Audit Trail**: Records every request, policy decision, approval, budget change, and payment in order.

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
│                                      │    reason codes (e.g., CATEGORY_BLOCKED,                 │
│                                      │    PER_TX_LIMIT_EXCEEDED, EXCEEDS_CATEGORY_ENVELOPE)     │
├──────────────────────────────────────┼─────────────────────────────────────────────────────────┤
│ 2. "Bounded and gated"               │ ✅ Multi-tier envelopes: Total budgets, per-tx caps,     │
│                                      │    daily limits, and auto-approval thresholds            │
├──────────────────────────────────────┼─────────────────────────────────────────────────────────┤
│ 3. "Show the audit trail"            │ ✅ Chronological audit log capturing requests, policy    │
│                                      │    decisions, approvals, budget changes, and payments   │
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
- **Hierarchical Spending Envelopes**: Set department/project-level limits alongside granular category allocations (e.g., Office Supplies: ₹1,000 auto-approval, ₹5,000 per purchase, ₹10,000 total).
- **Category Blocklists**: High-risk categories such as gambling are always denied.
- **Trust & Risk Scores**: Each purchase gets a 0–100 score from trust signals stored with the catalog item: new or verified merchant, high-risk category, and unusual price.

### 2. Budget Ledger
- **Reserve, Then Capture**:
  1. *Reservation Phase*: Atomically reserves budget upon policy approval to prevent concurrent agent overspending.
  2. *Capture Phase*: Converts reservation to settled spend upon verified payment completion.
  3. *Release Phase*: Automatically releases reservations if the request is rejected or the hold expires after 15 minutes.
- **Concurrency Protection**: The policy row is locked before the balance is read and until the purchase commits, so two agents can never spend the same money.

### 3. Human-in-the-Loop Governance
- A purchase above the auto-approval threshold moves to `PENDING_APPROVAL`.
- Approvers can review the agent's natural-language reasoning, catalog facts, and risk score before approving or rejecting.

### 4. Seamless Razorpay Integration
- Server-side Razorpay Order generation ensures agents cannot manipulate order amounts or currencies.
- Razorpay Standard Checkout (`checkout.js`) handles the payment flow in Test Mode.
- Backend validates payment authenticity using `hmac.new(secret, message, hashlib.sha256)`.

### 5. Scoped Agent API Keys
- Issue keys (`agw_live_...`) for background agents. Only a SHA-256 hash is stored.
- Limit each key to certain categories and a maximum amount per purchase.

---

## 🔄 Transaction Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor Agent as Autonomous AI Agent
    participant API as AgentWallet API (FastAPI)
    participant Policy as Policy Engine (Deterministic)
    participant Ledger as Budget Ledger (PostgreSQL)
    actor Human as Human Approver
    participant Razorpay as Razorpay Gateway (Test Mode)

    Agent->>API: POST /api/v1/agent/runs (Intent / SKU / Price)
    API->>Policy: Evaluate Request (Category, Velocity, Envelopes)
    
    alt Policy Denied (e.g. Blocked Category or Over-Budget)
        Policy-->>API: DENY (Violation Reason Codes)
        API-->>Agent: decision DENY with reason codes
    else Exceeds Auto-Approval Threshold
        Policy-->>API: REQUIRE_APPROVAL
        API->>Ledger: Save as PENDING_APPROVAL (nothing reserved)
        API-->>Human: Escalate to Review Dashboard
        Human->>API: POST /api/v1/proposals/{id}/approve
        API->>Ledger: Reserve Funds (policy row locked)
    else Within Auto-Approval Bounds
        Policy-->>API: APPROVE
        API->>Ledger: Reserve Funds (policy row locked)
    end

    API->>Razorpay: POST /v1/orders (Server-side Order Creation)
    Razorpay-->>API: order_id (e.g. order_Nx82yZ...)
    API-->>Agent: Proposal Approved + Razorpay Order Ready

    Agent->>Razorpay: Launch Standard Checkout (checkout.js)
    Razorpay-->>Agent: Payment Completed (payment_id, signature)
    Agent->>API: POST /api/v1/payments/verify (payment_id, signature)
    API->>API: HMAC-SHA256 Signature Verification
    API->>Ledger: Capture Reservation -> Settled Spend
    API->>API: Append Audit Record
    API-->>Agent: Transaction Confirmed & Settled
```

---

## 🧪 Interactive Demo Scenarios

Open **Agent Procurement** and run these in order, without a reset in between ([tested](services/api/tests/integration/test_readme_demo.py)). The first three are one-click presets. For the last, type "Buy a 4K monitor".

| # | Scenario | Amount | Decision | Money held | What happens |
|---|:---|:---:|:---:|:---:|:---|
| **1** | **📄 A4 copier paper**<br>*(Office supplies)* | ₹800 | `APPROVE` | ₹800 | Under the ₹1,000 auto-approval threshold, so checkout opens straight away. |
| **2** | **🪑 Ergonomic chair**<br>*(Office supplies)* | ₹4,500 | `REQUIRE_APPROVAL` | None until approved | Over the threshold. A person approves it, then checkout opens. |
| **3** | **🎰 Casino chips**<br>*(Blocked category)* | ₹1,000 | `DENY` | None | Gambling is blocked by the policy. |
| **4** | **🖥️ 4K display**<br>*(Hardware)* | ₹28,000 | `DENY` | None | Over the ₹5,000 per-purchase limit. |

> 💡 **Demo Reset:** Click **Restore Initial State** in the sidebar or call `POST /api/v1/demo/reset` to restore the starting ₹20,000 budget.

---

## 💻 Tech Stack

### Frontend (`apps/web`)
- **Framework**: Next.js 16 (App Router), React 19, TypeScript
- **Styling**: Tailwind CSS
- **Checkout**: Razorpay Standard Checkout SDK (`checkout.js`)

### Backend (`services/api`)
- **Framework**: FastAPI (Python 3.12+)
- **Validation**: Pydantic v2 & Pydantic Settings
- **ORM & Database**: SQLAlchemy 2 (Async), PostgreSQL 16 or SQLite
- **Migrations**: Alembic
- **Testing & Quality**: Pytest, Pytest-Asyncio, Ruff, Mypy (Strict)

### Infrastructure & Deployment (`infra/`)
- **Containers**: Dockerfiles for Next.js and FastAPI, running as non-root users
- **Orchestration**: Docker Compose with PostgreSQL 16
- **CI/CD**: GitHub Actions runs lint, type checks, tests (including PostgreSQL), and a full Docker start

---

## ⚡ Quick Start & Installation

You need [Node.js 20.9+](https://nodejs.org) and [uv](https://docs.astral.sh/uv/getting-started/installation/), which also installs Python for you. No database, API keys, or accounts are needed.

```bash
git clone https://github.com/ayush-343/AgentWallet.git
cd AgentWallet
npm run dev
```

The first run installs everything, creates a SQLite database, and adds demo data. Ctrl-C stops both servers.

- **Dashboard**: [http://localhost:3000](http://localhost:3000)
- **API docs**: [http://localhost:8000/docs](http://localhost:8000/docs)

### Run with Docker and PostgreSQL

```bash
cp .env.example .env
npm run docker
```

### Pay through the real Razorpay test checkout

Without Razorpay keys, orders are created locally and the checkout window cannot take a payment. To complete one, copy `.env.example` to `.env` and add your own **Test Mode** keys. No real money moves.

### Run the checks

```bash
npm run check
```

This runs lint, type checks, all tests, and the production build. To include the PostgreSQL test, set `TEST_POSTGRES_URL` to a server where the user can create databases.

---

## 🤖 Agent Integration & Examples

The [`examples/`](examples/) directory has scripted agents that call the API with a scoped key. They follow fixed steps and do not use a language model:

- [`examples/autonomous_agent.py`](examples/autonomous_agent.py): a cloud agent buying within, above, and outside its limits.
- [`examples/gemini_autonomous_agent.py`](examples/gemini_autonomous_agent.py): the same flow written as LLM tool calls. It does not call Gemini yet.
- [`examples/browser_procurement_agent.py`](examples/browser_procurement_agent.py): a simulated shopping agent.

With the API running:

```bash
cd services/api && uv run python ../../examples/autonomous_agent.py
```

### Quick Example: Agent Submitting a Procurement Proposal

```python
import httpx

api = httpx.Client(
    base_url="http://localhost:8000/api/v1",
    # A demo key that may only buy cloud services.
    headers={"X-Agent-Key": "agw_live_k8s_autoscaler_prod_token_9f8e7d6c5b4a3"},
)

policy = api.get("/policies/active").json()
run = api.post(
    "/agent/runs",
    json={"policy_id": policy["id"], "request": "Purchase AWS EC2 cloud compute credits"},
).json()

print(run["decision"], run["item_name"], run["amount_paise"] / 100)
print("Trust score:", run["trust_score"])

if run["decision"] == "APPROVE":
    order = api.post(f"/proposals/{run['proposal_id']}/checkout").json()
    print("Order:", order["order_id"])
```

---

## 🔒 Security & Governance Model

- **Zero Credential Exposure**: AI agents never touch raw card data, UPI PINs, netbanking credentials, or private Razorpay API secrets.
- **Fails Closed**: If a purchase request is malformed or something breaks while it is checked, nothing is approved and no money is held.
- **HMAC-SHA256 Cryptographic Verification**: Payments cannot be marked successful without valid cryptographic signature verification against Razorpay webhook and checkout responses.
- **Idempotency & Replay Defense**: Webhooks and payment verifications check database state transitions to eliminate double-processing or replay attacks.
- **Concurrency Protection**: A row lock on the policy makes parallel purchases take turns.

---

## 📊 Presentation & Pitch Deck

- **Pitch Deck Presentation**: [AgentWallet_Presentation.pptx](AgentWallet_Presentation.pptx)
- **Interactive Slides**: [presentation_slides.html](presentation_slides.html)
- **Deck Generator**: [generate_pitch_deck.py](generate_pitch_deck.py)

---

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
