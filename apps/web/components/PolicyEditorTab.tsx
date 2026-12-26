"use client";

import React, { useState } from "react";
import { api } from "../lib/api";
import { CategoryEnvelope, Policy } from "../types";

interface PolicyEditorTabProps {
  activePolicy: Policy | null;
  allPolicies: Policy[];
  onPolicyUpdated: () => void;
}

export function PolicyEditorTab({
  activePolicy,
  allPolicies,
  onPolicyUpdated,
}: PolicyEditorTabProps) {
  const [isEditing, setIsEditing] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Form fields
  const [name, setName] = useState(
    activePolicy?.name || "Enterprise Autonomous FinOps Policy v2.1"
  );
  const [purpose, setPurpose] = useState(
    activePolicy?.purpose || "cloud infrastructure compute, generative ai api inference, saas tooling, and workstation equipment"
  );
  const [totalLimit, setTotalLimit] = useState(
    ((activePolicy?.total_limit_paise || 2000000) / 100).toString()
  );
  const [dailyLimit, setDailyLimit] = useState(
    ((activePolicy?.daily_limit_paise || 1000000) / 100).toString()
  );
  const [perTxLimit, setPerTxLimit] = useState(
    ((activePolicy?.per_transaction_limit_paise || 500000) / 100).toString()
  );
  const [approvalThreshold, setApprovalThreshold] = useState(
    ((activePolicy?.approval_threshold_paise || 200000) / 100).toString()
  );
  const [allowedCategories, setAllowedCategories] = useState(
    activePolicy?.allowed_categories.join(", ") ||
      "cloud_compute, saas_subscriptions, office_supplies, developer_tools, hardware"
  );
  const [blockedCategories, setBlockedCategories] = useState(
    activePolicy?.blocked_categories.join(", ") || "gambling, crypto, adult, speculative_assets"
  );
  const [allowedMerchants, setAllowedMerchants] = useState(
    activePolicy?.allowed_merchant_ids.join(", ") ||
      "aws-cloud-india, openai-platform, anthropic-api, staples-corporate, steelcase-workplace, apple-india"
  );
  const [newMerchantReview, setNewMerchantReview] = useState(
    activePolicy?.new_merchant_requires_approval ?? true
  );
  const [minTrustScore, setMinTrustScore] = useState(
    (activePolicy?.min_trust_score_auto_approve || 75).toString()
  );


  // Category Envelopes Form State
  const [envelopes, setEnvelopes] = useState<CategoryEnvelope[]>(
    activePolicy?.envelopes && activePolicy.envelopes.length > 0
      ? activePolicy.envelopes
      : [
          {
            category_code: "cloud_compute",
            name: "Cloud & Infrastructure",
            allocated_paise: 600000,
            recurring_period: "MONTHLY",
            per_tx_limit_paise: 400000,
            auto_approve_threshold_paise: 200000,
            is_active: true,
          },
          {
            category_code: "saas_subscriptions",
            name: "SaaS & AI APIs",
            allocated_paise: 400000,
            recurring_period: "MONTHLY",
            per_tx_limit_paise: 250000,
            auto_approve_threshold_paise: 100000,
            is_active: true,
          },
          {
            category_code: "office_supplies",
            name: "Office Supplies",
            allocated_paise: 1000000,
            recurring_period: "MONTHLY",
            per_tx_limit_paise: 500000,
            auto_approve_threshold_paise: 100000,
            is_active: true,
          },
        ]
  );

  const [newEnvCode, setNewEnvCode] = useState("");
  const [newEnvName, setNewEnvName] = useState("");
  const [newEnvAllocatedInr, setNewEnvAllocatedInr] = useState("3000");
  const [newEnvPerTxInr, setNewEnvPerTxInr] = useState("1500");
  const [newEnvAutoCapInr, setNewEnvAutoCapInr] = useState("1000");

  const handleAddEnvelope = () => {
    if (!newEnvCode.trim() || !newEnvName.trim()) return;
    const newEnv: CategoryEnvelope = {
      category_code: newEnvCode.trim().toLowerCase(),
      name: newEnvName.trim(),
      allocated_paise: Math.round(parseFloat(newEnvAllocatedInr || "0") * 100),
      recurring_period: "MONTHLY",
      per_tx_limit_paise: Math.round(parseFloat(newEnvPerTxInr || "0") * 100),
      auto_approve_threshold_paise: Math.round(
        parseFloat(newEnvAutoCapInr || "0") * 100
      ),
      is_active: true,
    };
    setEnvelopes([...envelopes, newEnv]);
    setNewEnvCode("");
    setNewEnvName("");
  };

  const handleRemoveEnvelope = (categoryCode: string) => {
    setEnvelopes(envelopes.filter((e) => e.category_code !== categoryCode));
  };

  const handleSavePolicy = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setErrorMsg(null);
    setSuccessMsg(null);

    try {
      const payload: Partial<Policy> = {
        name,
        purpose,
        currency: "INR",
        total_limit_paise: Math.round(parseFloat(totalLimit) * 100),
        daily_limit_paise: Math.round(parseFloat(dailyLimit) * 100),
        per_transaction_limit_paise: Math.round(parseFloat(perTxLimit) * 100),
        approval_threshold_paise: Math.round(
          parseFloat(approvalThreshold) * 100
        ),
        allowed_categories: allowedCategories
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        blocked_categories: blockedCategories
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        allowed_merchant_ids: allowedMerchants
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        new_merchant_requires_approval: newMerchantReview,
        min_trust_score_auto_approve: parseInt(minTrustScore, 10),
        envelopes,
      };

      const newPolicy = await api.createPolicy(payload);
      await api.activatePolicy(newPolicy.id);

      setSuccessMsg(
        `Created and activated Policy version v${newPolicy.version}!`
      );
      setIsEditing(false);
      onPolicyUpdated();
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to update policy");
    } finally {
      setIsLoading(false);
    }
  };

  const handleActivateVersion = async (policyId: string) => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      await api.activatePolicy(policyId);
      onPolicyUpdated();
      setSuccessMsg("Policy activated successfully!");
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to activate version");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* 1. Policy Header Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 rounded-2xl bg-[#0C2340]/60 border border-slate-800/90 shadow-xl backdrop-blur-md">
        <div>
          <div className="flex items-center gap-3">
            <h3 className="text-base font-bold text-slate-100 flex items-center gap-2">
              <span className="material-symbols-outlined text-cyan-400">
                policy
              </span>
              Policy Configuration & Spending Guardrails
            </h3>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-mono font-bold bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
              v{activePolicy?.version ?? 1} ACTIVE
            </span>
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Deterministic governance engine enforcing budget caps, merchant trust, and Category Envelopes.
          </p>
        </div>

        <button
          onClick={() => setIsEditing(!isEditing)}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-mono font-bold transition-all w-fit ${
            isEditing
              ? "bg-slate-800 text-slate-200 border border-slate-700"
              : "bg-gradient-to-r from-cyan-400 to-blue-400 hover:from-cyan-300 hover:to-blue-300 text-black shadow-glow"
          }`}
        >
          <span className="material-symbols-outlined text-base">
            {isEditing ? "close" : "edit"}
          </span>
          {isEditing ? "Cancel Editing" : "Modify Policy & Envelopes"}
        </button>
      </div>

      {successMsg && (
        <div className="p-3.5 rounded-xl bg-emerald-950/40 border border-emerald-500/40 text-xs text-emerald-300 flex items-center gap-2">
          <span className="material-symbols-outlined text-base text-emerald-400">
            check_circle
          </span>
          <span>{successMsg}</span>
        </div>
      )}

      {errorMsg && (
        <div className="p-3.5 rounded-xl bg-rose-950/40 border border-rose-500/40 text-xs text-rose-300 flex items-center gap-2">
          <span className="material-symbols-outlined text-base text-rose-400">
            error
          </span>
          <span>{errorMsg}</span>
        </div>
      )}

      {/* 2. Policy Editor Form / Viewer */}
      <form onSubmit={handleSavePolicy} className="space-y-6">
        {/* Category Spend Envelopes Configurator */}
        <div className="p-6 rounded-2xl bg-[#0C2340]/60 border border-slate-800/90 shadow-xl backdrop-blur-md space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-slate-800/80">
            <div>
              <h4 className="text-sm font-bold text-slate-100 flex items-center gap-2">
                <span className="material-symbols-outlined text-cyan-400 text-lg">
                  mail
                </span>
                Category Spend Envelopes ({envelopes.length})
              </h4>
              <p className="text-xs text-slate-400 mt-0.5">
                Autonomous spending limits partition your budget across business categories
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {envelopes.map((env) => (
              <div
                key={env.category_code}
                className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-start justify-between">
                    <div>
                      <span className="text-sm font-semibold text-slate-100 block">
                        {env.name}
                      </span>
                      <span className="text-[10px] font-mono text-cyan-400">
                        {env.category_code}
                      </span>
                    </div>
                    {isEditing && (
                      <button
                        type="button"
                        onClick={() => handleRemoveEnvelope(env.category_code)}
                        className="text-slate-500 hover:text-rose-400 p-1"
                        title="Remove Envelope"
                      >
                        <span className="material-symbols-outlined text-base">
                          delete
                        </span>
                      </button>
                    )}
                  </div>

                  <div className="mt-3 space-y-1.5 text-xs">
                    <div className="flex items-center justify-between text-slate-400">
                      <span>Allocation:</span>
                      <span className="font-mono font-bold text-slate-100">
                        ₹{(env.allocated_paise / 100).toLocaleString("en-IN")}
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-slate-400">
                      <span>Auto-Approve Cap:</span>
                      <span className="font-mono text-emerald-400 font-medium">
                        ≤ ₹{(env.auto_approve_threshold_paise / 100).toLocaleString("en-IN")}
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-slate-400">
                      <span>Per-Tx Cap:</span>
                      <span className="font-mono text-slate-300">
                        ₹{(env.per_tx_limit_paise / 100).toLocaleString("en-IN")}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="mt-3 pt-2 border-t border-slate-800/80 flex items-center justify-between text-[10px] font-mono text-slate-400">
                  <span>Period: {env.recurring_period || "Monthly"}</span>
                  <span className="text-emerald-400 font-semibold">Active</span>
                </div>
              </div>
            ))}
          </div>

          {/* Add Envelope Form Row (when editing) */}
          {isEditing && (
            <div className="mt-4 p-4 rounded-xl bg-slate-950/80 border border-slate-800/90 space-y-3">
              <span className="text-xs font-semibold text-slate-300 block">
                + Add New Category Envelope
              </span>
              <div className="grid grid-cols-1 sm:grid-cols-5 gap-3">
                <input
                  type="text"
                  placeholder="Code (e.g. devops)"
                  value={newEnvCode}
                  onChange={(e) => setNewEnvCode(e.target.value)}
                  className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-cyan-500"
                />
                <input
                  type="text"
                  placeholder="Name (e.g. DevOps Tools)"
                  value={newEnvName}
                  onChange={(e) => setNewEnvName(e.target.value)}
                  className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-cyan-500"
                />
                <input
                  type="number"
                  placeholder="Budget (₹)"
                  value={newEnvAllocatedInr}
                  onChange={(e) => setNewEnvAllocatedInr(e.target.value)}
                  className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-xs font-mono text-slate-100 placeholder-slate-500 focus:outline-none focus:border-cyan-500"
                />
                <input
                  type="number"
                  placeholder="Auto-Cap (₹)"
                  value={newEnvAutoCapInr}
                  onChange={(e) => setNewEnvAutoCapInr(e.target.value)}
                  className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-xs font-mono text-slate-100 placeholder-slate-500 focus:outline-none focus:border-cyan-500"
                />
                <button
                  type="button"
                  onClick={handleAddEnvelope}
                  disabled={!newEnvCode.trim() || !newEnvName.trim()}
                  className="px-3 py-1.5 rounded-lg text-xs font-mono font-bold text-black bg-cyan-400 hover:bg-cyan-300 disabled:opacity-50 transition-colors"
                >
                  Add
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Global Financial Guardrails */}
        <div className="p-6 rounded-2xl bg-[#0C2340]/60 border border-slate-800/90 shadow-xl backdrop-blur-md space-y-4">
          <h4 className="text-sm font-bold text-slate-100 pb-3 border-b border-slate-800/80 flex items-center gap-2">
            <span className="material-symbols-outlined text-purple-400 text-lg">
              tune
            </span>
            Global Spending Limits & Approval Triggers
          </h4>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <div>
              <label className="block text-xs font-mono text-slate-400 mb-1">
                Total Budget (₹ INR)
              </label>
              <input
                type="number"
                disabled={!isEditing}
                value={totalLimit}
                onChange={(e) => setTotalLimit(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-800 text-sm font-mono text-slate-100 disabled:opacity-60 focus:outline-none focus:border-cyan-500"
              />
            </div>

            <div>
              <label className="block text-xs font-mono text-slate-400 mb-1">
                Daily Velocity Cap (₹ INR)
              </label>
              <input
                type="number"
                disabled={!isEditing}
                value={dailyLimit}
                onChange={(e) => setDailyLimit(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-800 text-sm font-mono text-slate-100 disabled:opacity-60 focus:outline-none focus:border-cyan-500"
              />
            </div>

            <div>
              <label className="block text-xs font-mono text-slate-400 mb-1">
                Max Per Transaction (₹ INR)
              </label>
              <input
                type="number"
                disabled={!isEditing}
                value={perTxLimit}
                onChange={(e) => setPerTxLimit(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-800 text-sm font-mono text-slate-100 disabled:opacity-60 focus:outline-none focus:border-cyan-500"
              />
            </div>

            <div>
              <label className="block text-xs font-mono text-slate-400 mb-1">
                Auto-Approve Threshold (₹ INR)
              </label>
              <input
                type="number"
                disabled={!isEditing}
                value={approvalThreshold}
                onChange={(e) => setApprovalThreshold(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-800 text-sm font-mono text-slate-100 disabled:opacity-60 focus:outline-none focus:border-cyan-500"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">
                Allowed Category Codes (Comma-Separated)
              </label>
              <input
                type="text"
                disabled={!isEditing}
                value={allowedCategories}
                onChange={(e) => setAllowedCategories(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-800 text-xs font-mono text-slate-100 disabled:opacity-60 focus:outline-none focus:border-cyan-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">
                Blocked Category Codes (Strict Deny)
              </label>
              <input
                type="text"
                disabled={!isEditing}
                value={blockedCategories}
                onChange={(e) => setBlockedCategories(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-800 text-xs font-mono text-rose-300 disabled:opacity-60 focus:outline-none focus:border-rose-500"
              />
            </div>
          </div>

          {isEditing && (
            <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-800">
              <button
                type="button"
                onClick={() => setIsEditing(false)}
                className="px-4 py-2 rounded-xl text-xs text-slate-400 hover:text-slate-200"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={isLoading}
                className="px-5 py-2.5 rounded-xl text-xs font-bold font-mono text-black bg-gradient-to-r from-cyan-400 to-blue-400 hover:from-cyan-300 hover:to-blue-300 shadow-glow disabled:opacity-50 transition-all"
              >
                {isLoading ? "Publishing..." : "Publish & Activate New Policy Version"}
              </button>
            </div>
          )}
        </div>
      </form>

      {/* 3. Version History */}
      <div className="p-6 rounded-2xl bg-[#0C2340]/60 border border-slate-800/90 shadow-xl backdrop-blur-md">
        <h4 className="text-sm font-bold text-slate-100 pb-3 border-b border-slate-800/80 flex items-center gap-2">
          <span className="material-symbols-outlined text-cyan-400 text-lg">
            history_toggle_off
          </span>
          Policy Version History & Immutable Snapshots ({allPolicies.length})
        </h4>

        <div className="mt-4 divide-y divide-slate-800/60">
          {allPolicies.map((pol) => (
            <div
              key={pol.id}
              className="py-3.5 flex items-center justify-between gap-4 text-xs"
            >
              <div className="flex items-center gap-3">
                <span className="font-mono font-bold text-slate-100 text-sm">
                  v{pol.version}
                </span>
                <div>
                  <div className="font-semibold text-slate-200 flex items-center gap-2">
                    {pol.name}
                    <span
                      className={`px-2 py-0.2 rounded-full text-[10px] font-mono font-semibold ${
                        pol.status === "ACTIVE"
                          ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                          : "bg-slate-800 text-slate-400 border border-slate-700"
                      }`}
                    >
                      {pol.status}
                    </span>
                  </div>
                  <span className="text-[11px] text-slate-400 font-mono">
                    Limit: ₹{(pol.total_limit_paise / 100).toLocaleString("en-IN")} • Created:{" "}
                    {new Date(pol.created_at).toLocaleDateString()}
                  </span>
                </div>
              </div>

              {pol.status !== "ACTIVE" && (
                <button
                  onClick={() => handleActivateVersion(pol.id)}
                  disabled={isLoading}
                  className="px-3 py-1.5 rounded-lg text-xs font-mono font-medium text-cyan-300 hover:text-cyan-100 bg-cyan-500/10 hover:bg-cyan-500/20 border border-cyan-500/30 transition-colors"
                >
                  Rollback / Activate
                </button>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
