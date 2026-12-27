"use client";

import { useState } from "react";
import { api } from "../lib/api";
import { AgentApiKey, CategoryEnvelope, Policy, UserProfile } from "../types";

interface OnboardingWizardProps {
  onComplete: (user: UserProfile, policy: Policy) => void;
  onCancel: () => void;
  currentName: string;
  paymentsSimulated: boolean;
}

interface EnvelopeDraft {
  category_code: string;
  name: string;
  allocated_inr: number;
  per_tx_limit_inr: number;
  auto_approve_threshold_inr: number;
  recurring_period: string;
}

export function OnboardingWizard({
  onComplete,
  onCancel,
  currentName,
  paymentsSimulated,
}: OnboardingWizardProps) {
  const [step, setStep] = useState<number>(1);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Step 1: The owner's name
  const [displayName, setDisplayName] = useState(currentName);

  // Step 2: Policy & Master Budget
  const [policyName, setPolicyName] = useState("Agent spending policy");
  const [totalLimitInr, setTotalLimitInr] = useState(20000);
  const [dailyLimitInr, setDailyLimitInr] = useState(10000);
  const [perTxLimitInr, setPerTxLimitInr] = useState(5000);
  const [autoApproveCapInr, setAutoApproveCapInr] = useState(2000);

  // Step 3: Category Envelopes Division
  const [envelopes, setEnvelopes] = useState<EnvelopeDraft[]>([
    {
      category_code: "cloud_compute",
      name: "Cloud Infrastructure & Compute",
      allocated_inr: 10000,
      per_tx_limit_inr: 5000,
      auto_approve_threshold_inr: 2000,
      recurring_period: "MONTHLY",
    },
    {
      category_code: "saas_subscriptions",
      name: "SaaS & Generative AI APIs",
      allocated_inr: 6000,
      per_tx_limit_inr: 3000,
      auto_approve_threshold_inr: 1500,
      recurring_period: "MONTHLY",
    },
    {
      category_code: "office_supplies",
      name: "Workplace & Facilities Operations",
      allocated_inr: 4000,
      per_tx_limit_inr: 2000,
      auto_approve_threshold_inr: 1000,
      recurring_period: "MONTHLY",
    },
  ]);

  // Step 4: Initial Agent Key
  const [agentName, setAgentName] = useState("Kubernetes Cluster Auto-Scaler Bot");
  const [selectedCategories, setSelectedCategories] = useState<string[]>([
    "cloud_compute",
    "saas_subscriptions",
  ]);
  const [createdAgentKey, setCreatedAgentKey] = useState<AgentApiKey | null>(null);
  const [createdPolicy, setCreatedPolicy] = useState<Policy | null>(null);
  const [createdUser, setCreatedUser] = useState<UserProfile | null>(null);

  // Calculations for Step 3
  const totalAllocatedInr = envelopes.reduce((sum, e) => sum + e.allocated_inr, 0);
  const unallocatedInr = Math.max(0, totalLimitInr - totalAllocatedInr);

  const handleAddEnvelope = () => {
    setEnvelopes([
      ...envelopes,
      {
        category_code: `custom_${Date.now().toString().slice(-4)}`,
        name: "Developer Tools & APIs",
        allocated_inr: 2000,
        per_tx_limit_inr: 1000,
        auto_approve_threshold_inr: 500,
        recurring_period: "MONTHLY",
      },
    ]);
  };

  const handleUpdateEnvelope = (index: number, field: keyof EnvelopeDraft, val: any) => {
    const next = [...envelopes];
    next[index] = { ...next[index], [field]: val };
    setEnvelopes(next);
  };

  const handleRemoveEnvelope = (index: number) => {
    setEnvelopes(envelopes.filter((_, i) => i !== index));
  };

  const toggleAgentCategory = (cat: string) => {
    if (selectedCategories.includes(cat)) {
      setSelectedCategories(selectedCategories.filter((c) => c !== cat));
    } else {
      setSelectedCategories([...selectedCategories, cat]);
    }
  };

  // Final Submit Handler
  const handleCompleteSetup = async () => {
    setIsSubmitting(true);
    setErrorMsg(null);
    try {
      // 1. Save the owner's name
      const userRes = await api.updateMyProfile(displayName.trim());
      setCreatedUser(userRes);

      // 2. Create master financial policy with category envelopes
      const categoryEnvelopesPayload: Partial<CategoryEnvelope>[] = envelopes.map((e) => ({
        category_code: e.category_code,
        name: e.name,
        allocated_paise: Math.round(e.allocated_inr * 100),
        per_tx_limit_paise: Math.round(e.per_tx_limit_inr * 100),
        auto_approve_threshold_paise: Math.round(e.auto_approve_threshold_inr * 100),
        recurring_period: e.recurring_period,
        is_active: true,
      }));

      const policyPayload: Partial<Policy> = {
        name: policyName,
        purpose: "Autonomous cloud compute, AI inference, and workplace operations",
        currency: "INR",
        total_limit_paise: Math.round(totalLimitInr * 100),
        daily_limit_paise: Math.round(dailyLimitInr * 100),
        per_transaction_limit_paise: Math.round(perTxLimitInr * 100),
        approval_threshold_paise: Math.round(autoApproveCapInr * 100),
        allowed_categories: envelopes.map((e) => e.category_code),
        blocked_categories: ["gambling", "crypto", "adult"],
        allowed_merchant_ids: [
          "aws-cloud-india",
          "openai-platform",
          "anthropic-api",
          "staples-corporate",
          "steelcase-workplace",
          "apple-india",
        ],
        new_merchant_requires_approval: true,
        min_trust_score_auto_approve: 75,
        envelopes: categoryEnvelopesPayload as any,
      };

      const policyRes = await api.createPolicy(policyPayload);
      setCreatedPolicy(policyRes);

      // 3. Create initial Scoped Agent Key
      const keyRes = await api.createAgentKey({
        name: agentName,
        allowed_categories: selectedCategories.length > 0 ? selectedCategories : envelopes.map((e) => e.category_code),
        max_tx_amount_paise: Math.round(perTxLimitInr * 100),
      });
      setCreatedAgentKey(keyRes);

      // Advance to Step 5: Completion & Walkthrough
      setStep(5);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to initialize wallet and policy.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col items-center justify-center p-4 lg:p-8 font-sans">
      {/* Background Glows */}
      <div className="absolute top-1/4 left-1/4 w-96 h-96 bg-cyan-500/10 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute bottom-1/4 right-1/4 w-96 h-96 bg-purple-500/10 rounded-full blur-3xl pointer-events-none" />

      <div className="relative w-full max-w-4xl rounded-2xl bg-slate-900/90 border border-slate-800 backdrop-blur-xl shadow-2xl overflow-hidden flex flex-col">
        {/* Wizard Header */}
        <div className="px-8 py-6 border-b border-slate-800 bg-slate-900/60 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-cyan-500 to-purple-600 p-[1.5px]">
              <div className="w-full h-full rounded-xl bg-slate-950 flex items-center justify-center">
                <span className="material-symbols-outlined text-cyan-400 text-xl">
                  account_balance_wallet
                </span>
              </div>
            </div>
            <div>
              <h1 className="text-lg font-bold text-slate-100 flex items-center gap-2">
                Set up your wallet
              </h1>
              <p className="text-xs text-slate-400">
                Set your limits, divide the budget and give your first agent a key
              </p>
            </div>
          </div>

          {/* Step Indicator */}
          <div className="flex items-center gap-2 text-xs font-mono">
            {[1, 2, 3, 4, 5].map((s) => (
              <div
                key={s}
                className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold transition-all ${
                  step === s
                    ? "bg-cyan-500 text-slate-950 shadow-[0_0_12px_#06b6d4]"
                    : step > s
                    ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/40"
                    : "bg-slate-800 text-slate-500"
                }`}
              >
                {step > s ? "✓" : s}
              </div>
            ))}
          </div>
        </div>

        {/* Error Alert */}
        {errorMsg && (
          <div className="mx-8 mt-6 p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs flex items-center gap-2">
            <span className="material-symbols-outlined text-base">error</span>
            <span>{errorMsg}</span>
          </div>
        )}

        {/* Wizard Body */}
        <div className="p-8 flex-1 overflow-y-auto space-y-6">
          {/* STEP 1: Who owns the wallet */}
          {step === 1 && (
            <div className="space-y-6 animate-fadeIn">
              <div>
                <h2 className="text-base font-semibold text-slate-100 flex items-center gap-2">
                  <span className="material-symbols-outlined text-cyan-400">badge</span>
                  Step 1: Your name
                </h2>
                <p className="text-xs text-slate-400 mt-1">
                  It appears in the dashboard. A new policy replaces the active one. Money already
                  spent or set aside still counts against the new limits.
                </p>
              </div>

              <div className="max-w-sm">
                <label htmlFor="owner-name" className="block text-xs font-medium text-slate-300 mb-1">
                  Name
                </label>
                <input
                  id="owner-name"
                  type="text"
                  value={displayName}
                  maxLength={100}
                  onChange={(e) => setDisplayName(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-slate-950 border border-slate-800 focus:border-cyan-400 focus:outline-none text-xs text-slate-100"
                />
              </div>

              <p className="p-4 rounded-xl bg-slate-950/80 border border-slate-800/80 text-xs text-slate-300">
                {paymentsSimulated
                  ? "The server has no Razorpay keys, so payments will be simulated. To use Razorpay's test mode, set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET on the server."
                  : "Payments will go through Razorpay's test mode, using the keys set on the server."}
              </p>
            </div>
          )}

          {/* STEP 2: Master Wallet & Core Limits */}
          {step === 2 && (
            <div className="space-y-6 animate-fadeIn">
              <div>
                <h2 className="text-base font-semibold text-slate-100 flex items-center gap-2">
                  <span className="material-symbols-outlined text-purple-400">tune</span>
                  Step 2: Master Financial Wallet Limits
                </h2>
                <p className="text-xs text-slate-400 mt-1">
                  Define the master monthly spending boundary and deterministic velocity guardrails.
                </p>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Financial Policy Name
                </label>
                <input
                  type="text"
                  value={policyName}
                  onChange={(e) => setPolicyName(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-slate-950 border border-slate-800 focus:border-purple-400 focus:outline-none text-xs text-slate-100"
                />
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="p-4 rounded-xl bg-slate-950 border border-slate-800">
                  <label className="block text-xs font-medium text-slate-300 mb-1 flex items-center justify-between">
                    <span>Total Monthly Wallet Budget (INR)</span>
                    <span className="text-cyan-400 font-mono font-bold">₹{totalLimitInr.toLocaleString()}</span>
                  </label>
                  <input
                    type="range"
                    min="5000"
                    max="100000"
                    step="1000"
                    value={totalLimitInr}
                    onChange={(e) => setTotalLimitInr(Number(e.target.value))}
                    className="w-full accent-cyan-400"
                  />
                  <span className="text-[10px] text-slate-500">Maximum spending limit across all AI agents per month</span>
                </div>

                <div className="p-4 rounded-xl bg-slate-950 border border-slate-800">
                  <label className="block text-xs font-medium text-slate-300 mb-1 flex items-center justify-between">
                    <span>Daily Velocity Cap (INR)</span>
                    <span className="text-purple-400 font-mono font-bold">₹{dailyLimitInr.toLocaleString()}</span>
                  </label>
                  <input
                    type="range"
                    min="1000"
                    max={totalLimitInr}
                    step="500"
                    value={dailyLimitInr}
                    onChange={(e) => setDailyLimitInr(Number(e.target.value))}
                    className="w-full accent-purple-400"
                  />
                  <span className="text-[10px] text-slate-500">Maximum aggregate spending permissible in a single 24-hour window</span>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="p-4 rounded-xl bg-slate-950 border border-slate-800">
                  <label className="block text-xs font-medium text-slate-300 mb-1 flex items-center justify-between">
                    <span>Per-Transaction Cap (INR)</span>
                    <span className="text-amber-400 font-mono font-bold">₹{perTxLimitInr.toLocaleString()}</span>
                  </label>
                  <input
                    type="range"
                    min="500"
                    max={dailyLimitInr}
                    step="500"
                    value={perTxLimitInr}
                    onChange={(e) => setPerTxLimitInr(Number(e.target.value))}
                    className="w-full accent-amber-400"
                  />
                  <span className="text-[10px] text-slate-500">Any single transaction exceeding this amount will be rejected</span>
                </div>

                <div className="p-4 rounded-xl bg-slate-950 border border-slate-800">
                  <label className="block text-xs font-medium text-slate-300 mb-1 flex items-center justify-between">
                    <span>Autonomous Auto-Approve Threshold (INR)</span>
                    <span className="text-emerald-400 font-mono font-bold">₹{autoApproveCapInr.toLocaleString()}</span>
                  </label>
                  <input
                    type="range"
                    min="200"
                    max={perTxLimitInr}
                    step="200"
                    value={autoApproveCapInr}
                    onChange={(e) => setAutoApproveCapInr(Number(e.target.value))}
                    className="w-full accent-emerald-400"
                  />
                  <span className="text-[10px] text-slate-500">Purchases up to this amount approve without human manager intervention</span>
                </div>
              </div>
            </div>
          )}

          {/* STEP 3: Category Envelopes Division */}
          {step === 3 && (
            <div className="space-y-6 animate-fadeIn">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-100 flex items-center gap-2">
                    <span className="material-symbols-outlined text-cyan-400">pie_chart</span>
                    Step 3: Divide Wallet into Category Envelopes
                  </h2>
                  <p className="text-xs text-slate-400 mt-1">
                    Allocate your ₹{totalLimitInr.toLocaleString()} master budget into dedicated category envelopes.
                  </p>
                </div>
                <button
                  onClick={handleAddEnvelope}
                  className="px-3 py-1.5 rounded-xl bg-cyan-500/10 hover:bg-cyan-500/20 text-cyan-300 border border-cyan-500/30 text-xs font-semibold flex items-center gap-1 transition-all"
                >
                  <span className="material-symbols-outlined text-sm">add</span>
                  + Add Envelope
                </button>
              </div>

              {/* Allocation Progress Bar */}
              <div className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-2">
                <div className="flex items-center justify-between text-xs font-mono">
                  <span>
                    Allocated: <strong className="text-cyan-400">₹{totalAllocatedInr.toLocaleString()}</strong> / ₹{totalLimitInr.toLocaleString()}
                  </span>
                  <span className={unallocatedInr === 0 ? "text-emerald-400" : "text-amber-400"}>
                    {unallocatedInr === 0 ? "100% Allocated" : `₹${unallocatedInr.toLocaleString()} Unallocated Buffer`}
                  </span>
                </div>
                <div className="w-full h-2.5 rounded-full bg-slate-800 overflow-hidden flex">
                  <div
                    className="h-full bg-gradient-to-r from-cyan-500 to-purple-600 transition-all duration-500"
                    style={{ width: `${Math.min(100, (totalAllocatedInr / totalLimitInr) * 100)}%` }}
                  />
                </div>
              </div>

              {/* Envelopes List */}
              <div className="space-y-3">
                {envelopes.map((env, idx) => (
                  <div
                    key={idx}
                    className="p-4 rounded-xl bg-slate-950 border border-slate-800 space-y-3 hover:border-slate-700 transition-all"
                  >
                    <div className="flex items-center justify-between gap-3">
                      <input
                        type="text"
                        value={env.name}
                        onChange={(e) => handleUpdateEnvelope(idx, "name", e.target.value)}
                        className="font-semibold text-xs text-slate-100 bg-transparent border-b border-dashed border-slate-700 focus:border-cyan-400 focus:outline-none flex-1 pb-0.5"
                      />
                      <button
                        onClick={() => handleRemoveEnvelope(idx)}
                        disabled={envelopes.length <= 1}
                        className="text-slate-500 hover:text-rose-400 disabled:opacity-30 p-1"
                        title="Remove Envelope"
                      >
                        <span className="material-symbols-outlined text-sm">delete</span>
                      </button>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                      <div>
                        <label className="block text-[11px] text-slate-400 mb-1">
                          Monthly Allocation (INR)
                        </label>
                        <input
                          type="number"
                          value={env.allocated_inr}
                          onChange={(e) => handleUpdateEnvelope(idx, "allocated_inr", Number(e.target.value))}
                          className="w-full px-2.5 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-cyan-300 font-mono text-xs focus:outline-none focus:border-cyan-400"
                        />
                      </div>
                      <div>
                        <label className="block text-[11px] text-slate-400 mb-1">
                          Per-Tx Limit (INR)
                        </label>
                        <input
                          type="number"
                          value={env.per_tx_limit_inr}
                          onChange={(e) => handleUpdateEnvelope(idx, "per_tx_limit_inr", Number(e.target.value))}
                          className="w-full px-2.5 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-purple-300 font-mono text-xs focus:outline-none focus:border-purple-400"
                        />
                      </div>
                      <div>
                        <label className="block text-[11px] text-slate-400 mb-1">
                          Auto-Approve Cap (INR)
                        </label>
                        <input
                          type="number"
                          value={env.auto_approve_threshold_inr}
                          onChange={(e) => handleUpdateEnvelope(idx, "auto_approve_threshold_inr", Number(e.target.value))}
                          className="w-full px-2.5 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-emerald-300 font-mono text-xs focus:outline-none focus:border-emerald-400"
                        />
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* STEP 4: Connect AI Agent & Key Generation */}
          {step === 4 && (
            <div className="space-y-6 animate-fadeIn">
              <div>
                <h2 className="text-base font-semibold text-slate-100 flex items-center gap-2">
                  <span className="material-symbols-outlined text-emerald-400">smart_toy</span>
                  Step 4: Connect Your First Autonomous Agent
                </h2>
                <p className="text-xs text-slate-400 mt-1">
                  Generate a scoped API key restricting your AI agent to specific category envelopes.
                </p>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Agent / Bot Identifier Name
                </label>
                <input
                  type="text"
                  value={agentName}
                  onChange={(e) => setAgentName(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-slate-950 border border-slate-800 focus:border-emerald-400 focus:outline-none text-xs text-slate-100"
                  placeholder="e.g. Kubernetes Cluster Auto-Scaler Bot"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-2">
                  Select Allowed Category Envelopes for this Agent
                </label>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  {envelopes.map((env) => {
                    const isSelected = selectedCategories.includes(env.category_code);
                    return (
                      <button
                        key={env.category_code}
                        type="button"
                        onClick={() => toggleAgentCategory(env.category_code)}
                        className={`p-3 rounded-xl border text-left text-xs transition-all flex items-center justify-between ${
                          isSelected
                            ? "bg-cyan-500/10 border-cyan-500/40 text-cyan-300"
                            : "bg-slate-950 border-slate-800 text-slate-400 hover:border-slate-700"
                        }`}
                      >
                        <div>
                          <div className="font-semibold text-slate-200">{env.name}</div>
                          <div className="text-[10px] text-slate-500 font-mono">₹{env.allocated_inr.toLocaleString()} / mo cap</div>
                        </div>
                        <span className="material-symbols-outlined text-base">
                          {isSelected ? "check_circle" : "radio_button_unchecked"}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

          {/* STEP 5: Completion & Ready Walkthrough */}
          {step === 5 && createdPolicy && createdUser && (
            <div className="space-y-6 animate-fadeIn">
              <div className="text-center space-y-2 py-4">
                <div className="w-14 h-14 mx-auto rounded-full bg-emerald-500/20 border border-emerald-500/40 flex items-center justify-center text-emerald-400 shadow-[0_0_20px_#10b981]">
                  <span className="material-symbols-outlined text-3xl">done_all</span>
                </div>
                <h2 className="text-lg font-bold text-slate-100">
                  Your policy is active
                </h2>
                <p className="text-xs text-slate-400 max-w-md mx-auto">
                  Agents can now spend up to <strong>₹{totalLimitInr.toLocaleString("en-IN")}</strong>,
                  minus anything already spent or set aside.
                </p>
              </div>

              {createdAgentKey && (
                <div className="p-4 rounded-xl bg-slate-950 border border-emerald-500/30 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-emerald-400 flex items-center gap-1.5">
                      <span className="material-symbols-outlined text-sm">key</span>
                      Your agent&apos;s key
                    </span>
                    <span className="text-xs text-slate-400">Copy it now. It is not shown again.</span>
                  </div>
                  <div className="p-2.5 rounded-lg bg-slate-900 font-mono text-xs text-cyan-300 select-all break-all">
                    {createdAgentKey.raw_key}
                  </div>
                </div>
              )}

              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <div className="p-3 rounded-xl bg-slate-950 border border-slate-800">
                  <div className="text-[11px] text-slate-400">Total budget</div>
                  <div className="text-base font-bold text-cyan-400 mt-0.5">₹{totalLimitInr.toLocaleString()}</div>
                </div>
                <div className="p-3 rounded-xl bg-slate-950 border border-slate-800">
                  <div className="text-[11px] text-slate-400">Envelopes</div>
                  <div className="text-base font-bold text-purple-400 mt-0.5">{envelopes.length} Categories</div>
                </div>
                <div className="p-3 rounded-xl bg-slate-950 border border-slate-800">
                  <div className="text-[11px] text-slate-400">Payments</div>
                  <div className="text-base font-bold text-amber-400 mt-0.5">{paymentsSimulated ? "Simulated" : "Razorpay test"}</div>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Wizard Footer / Controls */}
        <div className="px-8 py-4 border-t border-slate-800 bg-slate-900/80 flex items-center justify-between">
          {step > 1 && step < 5 ? (
            <button
              onClick={() => setStep(step - 1)}
              disabled={isSubmitting}
              className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-400 hover:text-slate-200 transition-colors"
            >
              Back
            </button>
          ) : step === 1 ? (
            <button
              onClick={onCancel}
              className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-400 hover:text-slate-200 transition-colors"
            >
              Cancel
            </button>
          ) : (
            <div />
          )}

          {step < 4 && (
            <button
              onClick={() => setStep(step + 1)}
              disabled={displayName.trim().length < 2}
              className="px-5 py-2.5 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold text-xs flex items-center gap-1.5 transition-all disabled:opacity-50"
            >
              Continue
              <span className="material-symbols-outlined text-sm">arrow_forward</span>
            </button>
          )}

          {step === 4 && (
            <button
              onClick={handleCompleteSetup}
              disabled={isSubmitting}
              className="px-6 py-2.5 rounded-xl bg-gradient-to-r from-cyan-500 to-purple-600 hover:from-cyan-400 hover:to-purple-500 text-slate-950 font-bold text-xs flex items-center gap-2 transition-all disabled:opacity-50 shadow-[0_0_20px_#06b6d4]"
            >
              {isSubmitting ? "Activating Wallet..." : "Create Wallet & Launch"}
              <span className="material-symbols-outlined text-sm">rocket_launch</span>
            </button>
          )}

          {step === 5 && createdUser && createdPolicy && (
            <button
              onClick={() => onComplete(createdUser, createdPolicy)}
              className="w-full py-3 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-xs flex items-center justify-center gap-2 transition-all shadow-[0_0_20px_#10b981]"
            >
              Open the dashboard
              <span className="material-symbols-outlined text-sm">dashboard</span>
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
