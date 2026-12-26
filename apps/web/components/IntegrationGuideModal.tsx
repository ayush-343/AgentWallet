"use client";

import { useState } from "react";

interface IntegrationGuideModalProps {
  isOpen: boolean;
  onClose: () => void;
  agentKeyPrefix?: string;
}

type GuideTab = "architecture" | "mcp" | "python" | "envelopes" | "razorpay";

export function IntegrationGuideModal({
  isOpen,
  onClose,
  agentKeyPrefix = "agw_live_k8s_autoscaler_prod_token_9f8e7d6c5b4a3",
}: IntegrationGuideModalProps) {
  const [activeTab, setActiveTab] = useState<GuideTab>("architecture");
  const [copiedSection, setCopiedSection] = useState<string | null>(null);

  if (!isOpen) return null;

  const copyToClipboard = (text: string, id: string) => {
    navigator.clipboard.writeText(text);
    setCopiedSection(id);
    setTimeout(() => setCopiedSection(null), 2000);
  };

  const mcpConfigSnippet = `{
  "mcpServers": {
    "agentwallet": {
      "command": "python",
      "args": [
        "-m",
        "agentwallet.mcp_server",
        "--api-url",
        "http://localhost:8000/api/v1",
        "--api-key",
        "${agentKeyPrefix}"
      ]
    }
  }
}`;

  const pythonSnippet = `import requests

API_URL = "http://localhost:8000/api/v1"
AGENT_KEY = "${agentKeyPrefix}"

# 1. Fetch Active Policy and Category Envelopes
policy = requests.get(
    f"{API_URL}/policies/active",
    headers={"Authorization": f"Bearer {AGENT_KEY}"}
).json()
print(f"Connected to Policy: {policy['name']} (Limit: ₹{policy['total_limit_paise']/100:,.2f})")

# 2. Submit Autonomous Procurement Request
run_res = requests.post(
    f"{API_URL}/agent/runs",
    headers={"Authorization": f"Bearer {AGENT_KEY}"},
    json={
        "policy_id": policy["id"],
        "request": "Provision AWS EC2 compute instances for inference",
        "provider": "deterministic"
    }
).json()

proposal = run_res["proposals"][0]
print(f"Policy Decision: {proposal['evaluation']['decision']} (State: {proposal['state']})")
if proposal["state"] == "APPROVED":
    print("🟢 Budget atomically locked! Proceeding to checkout...")
`;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/80 backdrop-blur-md animate-fadeIn">
      <div className="relative w-full max-w-4xl max-h-[90vh] flex flex-col rounded-2xl bg-slate-900 border border-slate-800 shadow-2xl shadow-cyan-950/30 overflow-hidden">
        {/* Modal Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-800 bg-slate-900/80">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-cyan-500/10 border border-cyan-500/30 flex items-center justify-center text-cyan-400">
              <span className="material-symbols-outlined">menu_book</span>
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-100 flex items-center gap-2">
                AgentWallet Integration & Quickstart Guide
                <span className="px-2 py-0.5 rounded-full bg-cyan-500/10 text-cyan-300 border border-cyan-500/20 text-[10px] font-mono">
                  Production Ready
                </span>
              </h2>
              <p className="text-xs text-slate-400">
                Connect any AI Agent to Razorpay with deterministic budget envelopes & dual-ledger safety
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-slate-800 transition-colors"
          >
            <span className="material-symbols-outlined text-xl">close</span>
          </button>
        </div>

        {/* Navigation Tabs */}
        <div className="flex border-b border-slate-800 bg-slate-950/40 px-6 gap-2 overflow-x-auto">
          <button
            onClick={() => setActiveTab("architecture")}
            className={`py-3 px-3 text-xs font-medium border-b-2 transition-all whitespace-nowrap flex items-center gap-1.5 ${
              activeTab === "architecture"
                ? "border-cyan-400 text-cyan-300 bg-cyan-500/5"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <span className="material-symbols-outlined text-sm">hub</span>
            1. How It Works
          </button>
          <button
            onClick={() => setActiveTab("mcp")}
            className={`py-3 px-3 text-xs font-medium border-b-2 transition-all whitespace-nowrap flex items-center gap-1.5 ${
              activeTab === "mcp"
                ? "border-cyan-400 text-cyan-300 bg-cyan-500/5"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <span className="material-symbols-outlined text-sm">terminal</span>
            2. MCP Server (Claude/Cursor)
          </button>
          <button
            onClick={() => setActiveTab("python")}
            className={`py-3 px-3 text-xs font-medium border-b-2 transition-all whitespace-nowrap flex items-center gap-1.5 ${
              activeTab === "python"
                ? "border-cyan-400 text-cyan-300 bg-cyan-500/5"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <span className="material-symbols-outlined text-sm">code</span>
            3. Python SDK / Autonomous Bot
          </button>
          <button
            onClick={() => setActiveTab("envelopes")}
            className={`py-3 px-3 text-xs font-medium border-b-2 transition-all whitespace-nowrap flex items-center gap-1.5 ${
              activeTab === "envelopes"
                ? "border-cyan-400 text-cyan-300 bg-cyan-500/5"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <span className="material-symbols-outlined text-sm">pie_chart</span>
            4. Category Envelopes
          </button>
          <button
            onClick={() => setActiveTab("razorpay")}
            className={`py-3 px-3 text-xs font-medium border-b-2 transition-all whitespace-nowrap flex items-center gap-1.5 ${
              activeTab === "razorpay"
                ? "border-cyan-400 text-cyan-300 bg-cyan-500/5"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <span className="material-symbols-outlined text-sm">payments</span>
            5. Razorpay Checkout & Ledger
          </button>
        </div>

        {/* Modal Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6 text-sm text-slate-300">
          {activeTab === "architecture" && (
            <div className="space-y-4">
              <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-3">
                <h3 className="font-semibold text-slate-100 flex items-center gap-2">
                  <span className="material-symbols-outlined text-cyan-400">account_balance_wallet</span>
                  The Autonomous Spending Problem & The AgentWallet Solution
                </h3>
                <p className="text-xs text-slate-400 leading-relaxed">
                  Giving an AI agent direct access to corporate credit cards or unrestricted payment APIs is dangerous. AgentWallet sits directly between your autonomous agents and Razorpay as a financial control plane.
                </p>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-2">
                  <div className="p-3 rounded-lg bg-slate-900 border border-slate-800">
                    <div className="text-cyan-400 font-semibold text-xs mb-1">1. Policy & Envelopes</div>
                    <p className="text-[11px] text-slate-400">
                      Set total monthly wallet caps and split funds into category envelopes with strict per-transaction and auto-approval limits.
                    </p>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-900 border border-slate-800">
                    <div className="text-purple-400 font-semibold text-xs mb-1">2. Two-Phase Ledger</div>
                    <p className="text-[11px] text-slate-400">
                      Before checkout, funds are atomically reserved. Once Razorpay verifies the payment signature, funds are captured.
                    </p>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-900 border border-slate-800">
                    <div className="text-emerald-400 font-semibold text-xs mb-1">3. Human-in-the-Loop</div>
                    <p className="text-[11px] text-slate-400">
                      Items within safe limits approve automatically. High-value purchases or unusual spikes trigger instant human manager review.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          )}

          {activeTab === "mcp" && (
            <div className="space-y-4">
              <div>
                <h3 className="font-semibold text-slate-100">Connect via Model Context Protocol (MCP)</h3>
                <p className="text-xs text-slate-400 mt-1">
                  Add this to your Claude Desktop config (<code>claude_desktop_config.json</code>) or Cursor settings:
                </p>
              </div>

              <div className="relative rounded-xl bg-slate-950 border border-slate-800 p-4 font-mono text-xs text-cyan-300 overflow-x-auto">
                <button
                  onClick={() => copyToClipboard(mcpConfigSnippet, "mcp")}
                  className="absolute top-3 right-3 px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs flex items-center gap-1 transition-all"
                >
                  <span className="material-symbols-outlined text-sm">
                    {copiedSection === "mcp" ? "check" : "content_copy"}
                  </span>
                  {copiedSection === "mcp" ? "Copied!" : "Copy Config"}
                </button>
                <pre>{mcpConfigSnippet}</pre>
              </div>
            </div>
          )}

          {activeTab === "python" && (
            <div className="space-y-4">
              <div>
                <h3 className="font-semibold text-slate-100">Autonomous Agent Python SDK Example</h3>
                <p className="text-xs text-slate-400 mt-1">
                  Run this script from any external bot or cron job to query budget envelopes and submit procurement proposals:
                </p>
              </div>

              <div className="relative rounded-xl bg-slate-950 border border-slate-800 p-4 font-mono text-xs text-emerald-300 overflow-x-auto">
                <button
                  onClick={() => copyToClipboard(pythonSnippet, "py")}
                  className="absolute top-3 right-3 px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs flex items-center gap-1 transition-all"
                >
                  <span className="material-symbols-outlined text-sm">
                    {copiedSection === "py" ? "check" : "content_copy"}
                  </span>
                  {copiedSection === "py" ? "Copied!" : "Copy Code"}
                </button>
                <pre>{pythonSnippet}</pre>
              </div>
            </div>
          )}

          {activeTab === "envelopes" && (
            <div className="space-y-4">
              <h3 className="font-semibold text-slate-100">How Category Envelopes Work</h3>
              <p className="text-xs text-slate-400">
                Instead of giving an agent access to your entire ₹20,000 budget, you divide your wallet into envelopes:
              </p>
              <div className="space-y-2">
                <div className="p-3 rounded-lg bg-slate-950 border border-slate-800 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="material-symbols-outlined text-cyan-400">cloud</span>
                    <div>
                      <div className="text-xs font-semibold text-slate-200">Cloud Infrastructure & Compute</div>
                      <div className="text-[11px] text-slate-400">Allocated: ₹6,000.00 / mo | Auto-Approve Cap: ₹2,000.00</div>
                    </div>
                  </div>
                  <span className="text-xs font-mono text-cyan-400 font-semibold">Monthly Recurrence</span>
                </div>
                <div className="p-3 rounded-lg bg-slate-950 border border-slate-800 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="material-symbols-outlined text-purple-400">token</span>
                    <div>
                      <div className="text-xs font-semibold text-slate-200">SaaS & Generative AI APIs</div>
                      <div className="text-[11px] text-slate-400">Allocated: ₹4,000.00 / mo | Auto-Approve Cap: ₹1,000.00</div>
                    </div>
                  </div>
                  <span className="text-xs font-mono text-purple-400 font-semibold">Monthly Recurrence</span>
                </div>
                <div className="p-3 rounded-lg bg-slate-950 border border-slate-800 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="material-symbols-outlined text-amber-400">inventory_2</span>
                    <div>
                      <div className="text-xs font-semibold text-slate-200">Workplace & Facilities Operations</div>
                      <div className="text-[11px] text-slate-400">Allocated: ₹10,000.00 / mo | Auto-Approve Cap: ₹1,000.00</div>
                    </div>
                  </div>
                  <span className="text-xs font-mono text-amber-400 font-semibold">Monthly Recurrence</span>
                </div>
              </div>
            </div>
          )}

          {activeTab === "razorpay" && (
            <div className="space-y-4">
              <h3 className="font-semibold text-slate-100">Razorpay Test Mode Checkout & Settlement</h3>
              <p className="text-xs text-slate-400">
                AgentWallet is fully integrated with Razorpay Orders and Payments APIs:
              </p>
              <ol className="list-decimal list-inside space-y-2 text-xs text-slate-400">
                <li><strong className="text-slate-200">Order Creation:</strong> When an item is approved (or manager clicks Approve), a Razorpay order is generated with receipt tracking.</li>
                <li><strong className="text-slate-200">Checkout Modal:</strong> The standard Razorpay checkout modal opens with Test Cards and UPI simulators.</li>
                <li><strong className="text-slate-200">Signature Verification:</strong> The HMAC SHA256 signature is verified on the backend before budget state transitions from <code>RESERVED</code> to <code>CAPTURED</code>.</li>
                <li><strong className="text-slate-200">Audit Trail:</strong> Every state change is immutably recorded with cryptographic hash links.</li>
              </ol>
            </div>
          )}
        </div>

        {/* Modal Footer */}
        <div className="flex items-center justify-between px-6 py-4 border-t border-slate-800 bg-slate-900/80">
          <span className="text-xs text-slate-500">
            Hackathon Edition: Razorpay Buildathon 2026
          </span>
          <button
            onClick={onClose}
            className="px-4 py-2 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-xs transition-colors"
          >
            Got It, Let&apos;s Start
          </button>
        </div>
      </div>
    </div>
  );
}
