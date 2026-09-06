"use client";

import React, { useState } from "react";
import { AgentApiKey } from "../types";

interface AgentKeysTabProps {
  agentKeys: AgentApiKey[];
  onCreateKey: (payload: {
    name: string;
    allowed_categories: string[];
    max_tx_amount_paise?: number | null;
  }) => Promise<AgentApiKey | null>;
  onRevokeKey: (keyId: string) => Promise<void>;
  isLoading: boolean;
}

export function AgentKeysTab({
  agentKeys,
  onCreateKey,
  onRevokeKey,
  isLoading,
}: AgentKeysTabProps) {
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [newKeyName, setNewKeyName] = useState("");
  const [selectedCategories, setSelectedCategories] = useState<string[]>([
    "cloud_compute",
  ]);
  const [maxTxCapInr, setMaxTxCapInr] = useState<string>("2000");
  const [createdKeySecret, setCreatedKeySecret] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [copiedKey, setCopiedKey] = useState(false);

  const availableCategories = [
    { code: "cloud_compute", name: "Cloud & Infrastructure" },
    { code: "saas_subscriptions", name: "SaaS & AI APIs" },
    { code: "office_supplies", name: "Office Supplies" },
    { code: "stationery", name: "Stationery" },
  ];

  const handleToggleCategory = (code: string) => {
    if (selectedCategories.includes(code)) {
      setSelectedCategories(selectedCategories.filter((c) => c !== code));
    } else {
      setSelectedCategories([...selectedCategories, code]);
    }
  };

  const handleCreateSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newKeyName.trim() || selectedCategories.length === 0) return;

    setIsSubmitting(true);
    try {
      const maxPaise = maxTxCapInr ? Math.round(parseFloat(maxTxCapInr) * 100) : null;
      const result = await onCreateKey({
        name: newKeyName.trim(),
        allowed_categories: selectedCategories,
        max_tx_amount_paise: maxPaise,
      });

      if (result && result.raw_key) {
        setCreatedKeySecret(result.raw_key);
      }
      setIsCreateModalOpen(false);
      setNewKeyName("");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleCopySecret = (keyText: string) => {
    navigator.clipboard.writeText(keyText);
    setCopiedKey(true);
    setTimeout(() => setCopiedKey(false), 2500);
  };

  return (
    <div className="space-y-6">
      {/* Header Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 rounded-2xl bg-[#0C2340]/60 border border-slate-800/90 shadow-xl backdrop-blur-md">
        <div>
          <h3 className="text-base font-bold text-slate-100 flex items-center gap-2">
            <span className="material-symbols-outlined text-cyan-400">key</span>
            Autonomous Agent API Keys
          </h3>
          <p className="text-xs text-slate-400 mt-1">
            Provision scoped API keys with category envelope permissions and per-transaction limits for AI agents.
          </p>
        </div>

        <button
          onClick={() => {
            setCreatedKeySecret(null);
            setIsCreateModalOpen(true);
          }}
          className="flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-mono font-bold text-black bg-gradient-to-r from-cyan-400 to-blue-400 hover:from-cyan-300 hover:to-blue-300 shadow-glow transition-all w-fit"
        >
          <span className="material-symbols-outlined text-base">add</span>
          Generate Agent Key
        </button>
      </div>

      {/* One-Time Secret Key Display Banner */}
      {createdKeySecret && (
        <div className="p-5 rounded-2xl bg-emerald-950/40 border border-emerald-500/40 shadow-glow-emerald backdrop-blur-md">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <span className="material-symbols-outlined text-emerald-400 text-2xl">
                check_circle
              </span>
              <div>
                <h4 className="text-sm font-bold text-emerald-200">
                  New Agent API Key Generated!
                </h4>
                <p className="text-xs text-emerald-300/80 mt-0.5">
                  Make sure to copy your key now. For security reasons, you won&apos;t be able to see it again.
                </p>
              </div>
            </div>
            <button
              onClick={() => setCreatedKeySecret(null)}
              className="text-emerald-400 hover:text-emerald-200 p-1"
            >
              <span className="material-symbols-outlined text-base">close</span>
            </button>
          </div>

          <div className="mt-3 flex items-center gap-2 p-2.5 rounded-xl bg-black/50 border border-emerald-500/30">
            <span className="font-mono text-xs text-emerald-300 flex-1 select-all break-all">
              {createdKeySecret}
            </span>
            <button
              onClick={() => handleCopySecret(createdKeySecret)}
              className="flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-mono font-semibold bg-emerald-500/20 hover:bg-emerald-500/30 text-emerald-300 border border-emerald-500/40 transition-colors shrink-0"
            >
              <span className="material-symbols-outlined text-sm">
                {copiedKey ? "check" : "content_copy"}
              </span>
              {copiedKey ? "Copied!" : "Copy"}
            </button>
          </div>
        </div>
      )}

      {/* Keys Table */}
      <div className="p-6 rounded-2xl bg-[#0C2340]/60 border border-slate-800/90 shadow-xl backdrop-blur-md">
        <h4 className="text-sm font-bold text-slate-100 mb-4 flex items-center gap-2">
          <span className="material-symbols-outlined text-cyan-400 text-lg">
            vpn_key
          </span>
          Active Agent Credentials ({agentKeys.length})
        </h4>

        {agentKeys.length === 0 ? (
          <div className="py-12 text-center text-slate-400 text-xs flex flex-col items-center gap-2">
            <span className="material-symbols-outlined text-4xl text-slate-600">
              key_off
            </span>
            No agent API keys generated yet. Click &quot;Generate Agent Key&quot; above to provision one.
          </div>
        ) : (

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 font-mono text-[11px] uppercase">
                  <th className="pb-3 font-semibold">Agent Name</th>
                  <th className="pb-3 font-semibold">Key Prefix</th>
                  <th className="pb-3 font-semibold">Allowed Envelopes</th>
                  <th className="pb-3 font-semibold">Per-Tx Cap</th>
                  <th className="pb-3 font-semibold">Status</th>
                  <th className="pb-3 font-semibold">Created</th>
                  <th className="pb-3 font-semibold text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {agentKeys.map((key) => (
                  <tr key={key.id} className="group hover:bg-slate-900/40 transition-colors">
                    <td className="py-3.5 pr-3 font-semibold text-slate-100">
                      {key.name}
                    </td>
                    <td className="py-3.5 pr-3 font-mono text-cyan-300">
                      {key.key_prefix}
                    </td>
                    <td className="py-3.5 pr-3">
                      <div className="flex flex-wrap gap-1">
                        {key.allowed_categories.map((cat) => (
                          <span
                            key={cat}
                            className="px-2 py-0.5 rounded-md text-[10px] font-mono bg-blue-500/10 text-blue-300 border border-blue-500/20"
                          >
                            {cat}
                          </span>
                        ))}
                      </div>
                    </td>
                    <td className="py-3.5 pr-3 font-mono text-slate-200">
                      {key.max_tx_amount_paise
                        ? `₹${(key.max_tx_amount_paise / 100).toLocaleString("en-IN")}`
                        : "No limit"}
                    </td>
                    <td className="py-3.5 pr-3">
                      <span
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-mono font-semibold ${
                          key.is_active
                            ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                            : "bg-rose-500/15 text-rose-300 border border-rose-500/30"
                        }`}
                      >
                        <span
                          className={`w-1.5 h-1.5 rounded-full ${
                            key.is_active ? "bg-emerald-400" : "bg-rose-400"
                          }`}
                        />
                        {key.is_active ? "ACTIVE" : "REVOKED"}
                      </span>
                    </td>
                    <td className="py-3.5 pr-3 text-slate-400 font-mono text-[11px]">
                      {new Date(key.created_at).toLocaleDateString()}
                    </td>
                    <td className="py-3.5 text-right">
                      {key.is_active && (
                        <button
                          onClick={() => {
                            if (confirm(`Revoke agent key "${key.name}"?`)) {
                              onRevokeKey(key.id);
                            }
                          }}
                          className="px-2.5 py-1 rounded-lg text-[11px] font-mono font-medium text-rose-400 hover:text-rose-200 bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/20 transition-colors"
                        >
                          Revoke
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Integration Code Snippet Card */}
      <div className="p-6 rounded-2xl bg-[#0C2340]/60 border border-slate-800/90 shadow-xl backdrop-blur-md">
        <h4 className="text-sm font-bold text-slate-100 mb-3 flex items-center gap-2">
          <span className="material-symbols-outlined text-purple-400 text-lg">
            terminal
          </span>
          Model Context Protocol (MCP) & Python Agent Integration
        </h4>
        <p className="text-xs text-slate-400 leading-relaxed">
          Connect Cursor, Claude Desktop, LangChain, or custom autonomous agents to AgentWallet using standard MCP stdio protocol:
        </p>

        <div className="mt-4 grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="p-3.5 rounded-xl bg-slate-950 border border-slate-800 font-mono text-xs text-slate-300">
            <div className="text-[11px] text-slate-500 mb-2 font-semibold flex items-center justify-between">
              <span>Claude Desktop / Cursor config (mcp.json)</span>
              <button
                onClick={() =>
                  handleCopySecret(
                    JSON.stringify(
                      {
                        mcpServers: {
                          agentwallet: {
                            command: "uv",
                            args: ["run", "python", "-m", "app.mcp.server"],
                            env: {
                              AGENTWALLET_API_URL: "http://localhost:8000",
                              AGENTWALLET_API_KEY: "agw_live_k8s_autoscaler_prod_token_9f8e7d6c5b4a3",
                            },

                          },
                        },
                      },
                      null,
                      2
                    )
                  )
                }
                className="text-cyan-400 hover:text-cyan-300"
              >
                Copy JSON
              </button>
            </div>
            <pre className="overflow-x-auto text-[11px] text-cyan-300 leading-relaxed">
{`{
  "mcpServers": {
    "agentwallet": {
      "command": "uv",
      "args": ["run", "python", "-m", "app.mcp.server"],
      "env": {
        "AGENTWALLET_API_KEY": "agw_live_devops_secret_key_..."
      }
    }
  }
}`}
            </pre>
          </div>

          <div className="p-3.5 rounded-xl bg-slate-950 border border-slate-800 font-mono text-xs text-slate-300">
            <div className="text-[11px] text-slate-500 mb-2 font-semibold flex items-center justify-between">
              <span>Python / REST API Integration</span>
              <button
                onClick={() =>
                  handleCopySecret(
                    `import httpx\nres = httpx.post("http://localhost:8000/api/v1/agent/runs", headers={"Authorization": "Bearer agw_live_devops_..."}, json={"policy_id": "...", "request": "Order AWS compute credits"})`
                  )
                }
                className="text-cyan-400 hover:text-cyan-300"
              >
                Copy Python
              </button>
            </div>
            <pre className="overflow-x-auto text-[11px] text-purple-300 leading-relaxed">
{`import httpx

headers = {"Authorization": "Bearer agw_live_devops_..."}
payload = {
    "policy_id": "00000000-0000-0000-0000-000000000002",
    "request": "Purchase EC2 compute credits",
    "is_price_surge": False
}
resp = httpx.post("http://localhost:8000/api/v1/agent/runs", headers=headers, json=payload)`}
            </pre>
          </div>
        </div>
      </div>

      {/* Create Key Modal */}
      {isCreateModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <div className="w-full max-w-lg p-6 rounded-2xl bg-[#0A0F1D] border border-cyan-500/30 shadow-2xl space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <h4 className="text-base font-bold text-slate-100 flex items-center gap-2">
                <span className="material-symbols-outlined text-cyan-400">vpn_key</span>
                Generate Scoped Agent Key
              </h4>
              <button
                onClick={() => setIsCreateModalOpen(false)}
                className="text-slate-400 hover:text-slate-200"
              >
                <span className="material-symbols-outlined">close</span>
              </button>
            </div>

            <form onSubmit={handleCreateSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Agent Identifier / Bot Name
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. DevOps AutoScaler Bot"
                  value={newKeyName}
                  onChange={(e) => setNewKeyName(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900 border border-slate-800 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-cyan-500"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Allowed Category Envelopes (Multi-Select)
                </label>
                <div className="grid grid-cols-2 gap-2 mt-2">
                  {availableCategories.map((cat) => {
                    const isSelected = selectedCategories.includes(cat.code);
                    return (
                      <button
                        type="button"
                        key={cat.code}
                        onClick={() => handleToggleCategory(cat.code)}
                        className={`p-2.5 rounded-xl border text-left text-xs transition-all flex items-center gap-2 ${
                          isSelected
                            ? "bg-cyan-500/15 text-cyan-300 border-cyan-500/40 shadow-glow"
                            : "bg-slate-900/60 text-slate-400 border-slate-800 hover:border-slate-700"
                        }`}
                      >
                        <span className="material-symbols-outlined text-sm">
                          {isSelected ? "check_box" : "check_box_outline_blank"}
                        </span>
                        <span className="font-medium truncate">{cat.name}</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Max Spend Per Transaction Cap (₹ INR)
                </label>
                <input
                  type="number"
                  min="1"
                  step="1"
                  placeholder="e.g. 2000"
                  value={maxTxCapInr}
                  onChange={(e) => setMaxTxCapInr(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900 border border-slate-800 text-sm font-mono text-slate-100 placeholder-slate-500 focus:outline-none focus:border-cyan-500"
                />
              </div>

              <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-800">
                <button
                  type="button"
                  onClick={() => setIsCreateModalOpen(false)}
                  className="px-4 py-2 rounded-xl text-xs text-slate-400 hover:text-slate-200"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting || !newKeyName.trim() || selectedCategories.length === 0}
                  className="px-4 py-2 rounded-xl text-xs font-bold font-mono text-black bg-cyan-400 hover:bg-cyan-300 shadow-glow disabled:opacity-50 transition-all"
                >
                  {isSubmitting ? "Generating..." : "Generate Secret Token"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
