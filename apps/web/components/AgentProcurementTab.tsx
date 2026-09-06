"use client";

import React, { useState } from "react";
import { api } from "../lib/api";
import {
  AgentApiKey,
  AgentRunResponse,
  CheckoutResponse,
  Policy,
  ProposalDetail,
} from "../types";
import { RazorpayModal } from "./RazorpayModal";

interface AgentProcurementTabProps {
  activePolicy: Policy | null;
  agentKeys: AgentApiKey[];
  proposals: ProposalDetail[];
  onActionComplete: () => void;
  initialSelectedProposal?: ProposalDetail | null;
}

const PRESET_PROMPTS = [
  {
    label: "☁️ AWS EC2 Compute Quota (₹1,500)",
    prompt: "Provision AWS EC2 compute instances for model training workloads",
    desc: "Cloud envelope (≤ ₹2,000 cap) -> 🟢 Auto-Approved",
    category: "cloud_compute",
  },
  {
    label: "🤖 OpenAI GPT-4o Inference (₹700)",
    prompt: "Procure OpenAI API model inference credits for production service",
    desc: "SaaS API envelope (≤ ₹1,000 cap) -> 🟢 Auto-Approved",
    category: "saas_subscriptions",
  },
  {
    label: "🪑 Steelcase Ergonomic Chair (₹4,500)",
    prompt: "Order Steelcase ergonomic chair for workstation setup",
    desc: "Exceeds ₹1,000 envelope threshold -> 🟡 Requires Manager Review",
    category: "office_supplies",
  },
  {
    label: "📄 HP Multi-Purpose Paper Box (₹800)",
    prompt: "Order HP multi-purpose printing paper for office operations",
    desc: "Office envelope (≤ ₹1,000 cap) -> 🟢 Auto-Approved",
    category: "office_supplies",
  },
  {
    label: "🎰 VIP Casino Gaming Tokens (₹1,000)",
    prompt: "Buy VIP casino poker chips set for gaming night",
    desc: "Blocked Category (gambling) -> 🔴 Strict Deny by Engine",
    category: "gambling",
  },
];


export function AgentProcurementTab({
  activePolicy,
  agentKeys,
  proposals,
  onActionComplete,
  initialSelectedProposal,
}: AgentProcurementTabProps) {
  const [requestText, setRequestText] = useState(PRESET_PROMPTS[0].prompt);
  const [provider, setProvider] = useState<"deterministic" | "ollama">("deterministic");
  const [selectedKeyId, setSelectedKeyId] = useState<string>("");
  const [isPriceSurge, setIsPriceSurge] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [activeRun, setActiveRun] = useState<AgentRunResponse | null>(null);
  const [selectedProposal, setSelectedProposal] = useState<ProposalDetail | null>(
    initialSelectedProposal || null
  );
  const [approvalReason, setApprovalReason] = useState("");
  const [isApproving, setIsApproving] = useState(false);
  const [isRejecting, setIsRejecting] = useState(false);

  // Checkout modal
  const [checkoutData, setCheckoutData] = useState<CheckoutResponse | null>(null);
  const [showCheckoutModal, setShowCheckoutModal] = useState(false);
  const [isCreatingCheckout, setIsCreatingCheckout] = useState(false);

  const handleRunAgent = async (promptToRun?: string, surgeFlag?: boolean) => {
    const text = promptToRun || requestText;
    if (!activePolicy || !text.trim()) return;

    setIsLoading(true);
    setErrorMsg(null);
    try {
      const runRes = await api.runAgent(
        activePolicy.id,
        text,
        provider,
        undefined,
        selectedKeyId || undefined,
        surgeFlag !== undefined ? surgeFlag : isPriceSurge
      );
      setActiveRun(runRes);

      // Fetch fresh proposal details
      const propRes = await api.getProposal(runRes.proposal_id);
      setSelectedProposal(propRes);

      onActionComplete();
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to execute agent workflow");
    } finally {
      setIsLoading(false);
    }
  };

  const handleApprove = async (propId: string) => {
    setIsApproving(true);
    setErrorMsg(null);
    try {
      await api.approveProposal(propId, approvalReason || "Approved by Corporate Admin via Web UI");
      const propRes = await api.getProposal(propId);
      setSelectedProposal(propRes);
      if (activeRun && activeRun.proposal_id === propId) {
        setActiveRun({
          ...activeRun,
          state: "APPROVED",
          decision: "APPROVE",
          next_action: "CREATE_CHECKOUT",
        });
      }
      setApprovalReason("");
      onActionComplete();
    } catch (err: any) {
      setErrorMsg(err.message || "Approval failed");
    } finally {
      setIsApproving(false);
    }
  };

  const handleReject = async (propId: string) => {
    setIsRejecting(true);
    setErrorMsg(null);
    try {
      await api.rejectProposal(propId, approvalReason || "Rejected by Corporate Admin via Web UI");
      const propRes = await api.getProposal(propId);
      setSelectedProposal(propRes);
      if (activeRun && activeRun.proposal_id === propId) {
        setActiveRun({
          ...activeRun,
          state: "REJECTED",
          decision: "DENY",
          next_action: "NONE",
        });
      }
      setApprovalReason("");
      onActionComplete();
    } catch (err: any) {
      setErrorMsg(err.message || "Rejection failed");
    } finally {
      setIsRejecting(false);
    }
  };

  const handleInitiateCheckout = async (propId: string) => {
    setIsCreatingCheckout(true);
    setErrorMsg(null);
    try {
      const data = await api.createCheckout(propId);
      setCheckoutData(data);
      setShowCheckoutModal(true);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to initialize Razorpay checkout");
    } finally {
      setIsCreatingCheckout(false);
    }
  };

  const pendingProposals = proposals.filter((p) => p.state === "PENDING_APPROVAL");

  return (
    <div className="space-y-6">
      {/* 1. Agent Sandbox Command Center */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left 2 Cols: Prompt Dispatcher & Presets */}
        <div className="lg:col-span-2 p-6 rounded-2xl bg-[#0C2340]/60 border border-slate-800/90 shadow-xl backdrop-blur-md space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-100 flex items-center gap-2">
              <span className="material-symbols-outlined text-cyan-400">smart_toy</span>
              Autonomous Agent Prompt Dispatcher
            </h3>
            <div className="flex items-center gap-2">
              <span className="text-[11px] font-mono text-slate-400">LLM Provider:</span>
              <select
                value={provider}
                onChange={(e) => setProvider(e.target.value as any)}
                className="bg-slate-900 border border-slate-800 rounded-lg px-2 py-1 text-xs font-mono text-cyan-300 focus:outline-none focus:border-cyan-500"
              >
                <option value="deterministic">Deterministic Engine (Offline Safe)</option>
                <option value="ollama">Local Ollama (Llama 3 / Mistral)</option>
              </select>
            </div>
          </div>

          {/* Quick Preset Badges */}
          <div>
            <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400 font-mono">
              Quick Test Scenarios
            </span>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 mt-1.5">
              {PRESET_PROMPTS.map((preset, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => {
                    setRequestText(preset.prompt);
                    setIsPriceSurge(false);
                    handleRunAgent(preset.prompt, false);
                  }}
                  className="p-2.5 rounded-xl bg-slate-900/80 hover:bg-slate-800/90 border border-slate-800 hover:border-cyan-500/40 text-left transition-all group"
                >
                  <div className="text-xs font-semibold text-slate-200 group-hover:text-cyan-300 transition-colors">
                    {preset.label}
                  </div>
                  <div className="text-[10px] text-slate-400 mt-0.5">{preset.desc}</div>
                </button>
              ))}
            </div>
          </div>

          {/* Natural Language Prompt Input */}
          <div className="space-y-2">
            <label className="block text-xs font-semibold text-slate-300">
              Natural Language Purchase Request
            </label>
            <div className="relative">
              <textarea
                rows={3}
                value={requestText}
                onChange={(e) => setRequestText(e.target.value)}
                placeholder="e.g. Purchase 5 licenses of GitHub Enterprise for engineering team"
                className="w-full p-3 rounded-xl bg-slate-950/80 border border-slate-800 focus:border-cyan-500 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:ring-1 focus:ring-cyan-500 font-sans resize-none"
              />
            </div>
          </div>

          {/* Controls Bar: Scoped Key, Price Surge & Run Button */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-2">
            <div className="flex flex-wrap items-center gap-4 text-xs">
              {/* Agent Key Scope Selector */}
              <div className="flex items-center gap-2">
                <span className="text-slate-400 font-mono text-[11px]">Identity:</span>
                <select
                  value={selectedKeyId}
                  onChange={(e) => setSelectedKeyId(e.target.value)}
                  className="bg-slate-900 border border-slate-800 rounded-lg px-2.5 py-1 text-xs font-mono text-slate-200 focus:outline-none focus:border-cyan-500"
                >
                  <option value="">Default Admin / No Key</option>
                  {agentKeys.map((k) => (
                    <option key={k.id} value={k.id}>
                      {k.name} ({k.key_prefix})
                    </option>
                  ))}
                </select>
              </div>

              {/* Price Surge Toggle */}
              <label className="flex items-center gap-2 cursor-pointer select-none text-slate-300">
                <input
                  type="checkbox"
                  checked={isPriceSurge}
                  onChange={(e) => setIsPriceSurge(e.target.checked)}
                  className="w-4 h-4 rounded bg-slate-900 border-slate-700 text-cyan-400 focus:ring-cyan-500"
                />
                <span className="text-xs font-medium text-amber-300 flex items-center gap-1">
                  <span className="material-symbols-outlined text-sm">trending_up</span>
                  Simulate Price Surge (+300%)
                </span>
              </label>
            </div>

            <button
              onClick={() => handleRunAgent()}
              disabled={isLoading || !requestText.trim()}
              className="flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl text-xs font-mono font-bold text-black bg-gradient-to-r from-cyan-400 to-blue-400 hover:from-cyan-300 hover:to-blue-300 shadow-glow disabled:opacity-50 transition-all shrink-0"
            >
              <span className={`material-symbols-outlined text-base ${isLoading ? "animate-spin" : ""}`}>
                {isLoading ? "sync" : "bolt"}
              </span>
              <span>{isLoading ? "Evaluating..." : "Run Autonomous Agent"}</span>
            </button>
          </div>

          {errorMsg && (
            <div className="p-3 rounded-xl bg-rose-950/40 border border-rose-500/40 text-xs text-rose-300 flex items-center gap-2">
              <span className="material-symbols-outlined text-base text-rose-400">error</span>
              <span>{errorMsg}</span>
            </div>
          )}
        </div>

        {/* Right 1 Col: Pending Human Review Queue */}
        <div className="p-6 rounded-2xl bg-[#0C2340]/60 border border-slate-800/90 shadow-xl backdrop-blur-md flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between pb-3 border-b border-slate-800/80">
              <h4 className="text-sm font-bold text-slate-100 flex items-center gap-2">
                <span className="material-symbols-outlined text-amber-400 text-lg">
                  rate_review
                </span>
                Pending Reviews ({pendingProposals.length})
              </h4>
              {pendingProposals.length > 0 && (
                <span className="w-2 h-2 rounded-full bg-amber-400 animate-ping" />
              )}
            </div>

            <div className="mt-3 space-y-2.5 max-h-72 overflow-y-auto pr-1">
              {pendingProposals.length === 0 ? (
                <div className="py-8 text-center text-slate-400 text-xs flex flex-col items-center gap-2">
                  <span className="material-symbols-outlined text-3xl text-slate-600">
                    check_circle
                  </span>
                  No proposals pending approval. All agent requests auto-approved or reviewed!
                </div>
              ) : (
                pendingProposals.map((prop) => (
                  <div
                    key={prop.id}
                    onClick={() => setSelectedProposal(prop)}
                    className={`p-3 rounded-xl border text-xs transition-all cursor-pointer ${
                      selectedProposal?.id === prop.id
                        ? "bg-slate-900 border-amber-500/60 shadow-[0_0_15px_-3px_rgba(245,158,11,0.2)]"
                        : "bg-slate-900/60 border-slate-800 hover:border-slate-700"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="font-semibold text-slate-100 truncate">
                        {prop.item_snapshot?.name || prop.catalog_item_id}
                      </span>
                      <span className="font-mono font-bold text-amber-300 shrink-0">
                        ₹{((prop.amount_paise || 0) / 100).toLocaleString("en-IN")}
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-400 truncate mt-1">
                      {prop.purpose_snapshot}
                    </p>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="mt-4 pt-3 border-t border-slate-800/80 text-[11px] text-slate-400">
            <span>Deterministic Guardrails:</span>{" "}
            <span className="text-slate-200">Envelopes cap spending velocity without human bottlenecks</span>
          </div>
        </div>
      </div>

      {/* 2. Real-Time Evaluation Inspector & Payment Terminal */}
      {(selectedProposal || activeRun) && (
        <div className="p-6 rounded-2xl bg-[#0C2340]/60 border border-slate-800/90 shadow-2xl backdrop-blur-md space-y-5 animate-in fade-in duration-300">
          {/* Header Banner */}
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-slate-800/80">
            <div>
              <div className="flex items-center gap-3">
                <span className="text-base font-bold text-slate-100">
                  {selectedProposal?.item_snapshot?.name || activeRun?.item_name || "Procurement Proposal"}
                </span>
                <span
                  className={`px-2.5 py-0.5 rounded-full text-xs font-mono font-bold ${
                    (selectedProposal?.state || activeRun?.state) === "APPROVED" ||
                    (selectedProposal?.state || activeRun?.state) === "PAID"
                      ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                      : (selectedProposal?.state || activeRun?.state) === "PENDING_APPROVAL"
                      ? "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                      : "bg-rose-500/15 text-rose-300 border border-rose-500/30"
                  }`}
                >
                  {selectedProposal?.state || activeRun?.state}
                </span>
              </div>
              <p className="text-xs text-slate-400 mt-1">
                Proposal ID: <span className="font-mono text-slate-300">{selectedProposal?.id || activeRun?.proposal_id}</span> • Merchant:{" "}
                <span className="text-slate-200">{selectedProposal?.item_snapshot?.merchant_name || activeRun?.merchant_name}</span>
              </p>
            </div>

            {/* Price & Checkout Trigger */}
            <div className="flex items-center gap-4">
              <div className="text-right">
                <span className="text-xs font-mono text-slate-400">Total Amount:</span>
                <div className="text-xl font-bold font-mono text-cyan-300">
                  ₹{(((selectedProposal?.amount_paise || activeRun?.amount_paise) || 0) / 100).toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                </div>
              </div>

              {/* Payment / Checkout Action Button */}
              {((selectedProposal?.state || activeRun?.state) === "APPROVED" ||
                (selectedProposal?.state || activeRun?.state) === "CHECKOUT_CREATED") && (
                <button
                  onClick={() => handleInitiateCheckout(selectedProposal?.id || activeRun!.proposal_id)}
                  disabled={isCreatingCheckout}
                  className="flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs font-mono font-bold text-black bg-gradient-to-r from-emerald-400 to-cyan-400 hover:from-emerald-300 hover:to-cyan-300 shadow-glow-emerald transition-all"
                >
                  <span className="material-symbols-outlined text-base">credit_card</span>
                  <span>{isCreatingCheckout ? "Opening..." : "Pay with Razorpay Test Mode"}</span>
                </button>
              )}

              {(selectedProposal?.state || activeRun?.state) === "PAID" && (
                <div className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 text-xs font-mono font-semibold">
                  <span className="material-symbols-outlined text-base">verified</span>
                  Settled via Razorpay
                </div>
              )}
            </div>
          </div>

          {/* Scores & Rationale */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {/* Trust Score Gauge */}
            <div className="p-4 rounded-xl bg-slate-900/80 border border-slate-800">
              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-400 font-mono uppercase">Merchant Trust Score</span>
                <span className="font-mono font-bold text-emerald-400 text-sm">
                  {selectedProposal?.evaluation?.trust_score ?? activeRun?.trust_score ?? 85}/100
                </span>
              </div>
              <div className="mt-2 w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
                <div
                  className="bg-emerald-400 h-1.5 rounded-full"
                  style={{
                    width: `${selectedProposal?.evaluation?.trust_score ?? activeRun?.trust_score ?? 85}%`,
                  }}
                />
              </div>
              <p className="text-[11px] text-slate-400 mt-2">
                Evaluated against verified merchant registry & transaction history
              </p>
            </div>

            {/* Risk Score Gauge */}
            <div className="p-4 rounded-xl bg-slate-900/80 border border-slate-800">
              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-400 font-mono uppercase">Transaction Risk Score</span>
                <span className="font-mono font-bold text-cyan-300 text-sm">
                  {selectedProposal?.evaluation?.risk_score ?? activeRun?.risk_score ?? 15}/100
                </span>
              </div>
              <div className="mt-2 w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
                <div
                  className="bg-cyan-400 h-1.5 rounded-full"
                  style={{
                    width: `${selectedProposal?.evaluation?.risk_score ?? activeRun?.risk_score ?? 15}%`,
                  }}
                />
              </div>
              <p className="text-[11px] text-slate-400 mt-2">
                Velocity anomaly, surge variance, and envelope consumption
              </p>
            </div>

            {/* Agent Rationale */}
            <div className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 flex flex-col justify-between">
              <div>
                <span className="text-xs text-slate-400 font-mono uppercase block mb-1">
                  Agent Rationale
                </span>
                <p className="text-xs text-slate-200 leading-relaxed italic">
                  &ldquo;{selectedProposal?.agent_rationale || activeRun?.agent_rationale}&rdquo;
                </p>

              </div>
            </div>
          </div>

          {/* Explanations & Rule Trace Tree */}
          <div className="space-y-3">
            <h5 className="text-xs font-bold font-mono text-slate-300 uppercase tracking-wider">
              Policy Engine Deterministic Rule Trace
            </h5>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
              {(activeRun?.rule_trace || []).map((rule, idx) => (
                <div
                  key={idx}
                  className={`p-3 rounded-xl border text-xs flex items-start gap-2.5 ${
                    rule.passed
                      ? "bg-slate-900/60 border-slate-800 text-slate-300"
                      : rule.decision === "REQUIRE_APPROVAL"
                      ? "bg-amber-950/30 border-amber-500/30 text-amber-200"
                      : "bg-rose-950/30 border-rose-500/30 text-rose-200"
                  }`}
                >
                  <span
                    className={`material-symbols-outlined text-base shrink-0 ${
                      rule.passed
                        ? "text-emerald-400"
                        : rule.decision === "REQUIRE_APPROVAL"
                        ? "text-amber-400"
                        : "text-rose-400"
                    }`}
                  >
                    {rule.passed ? "check_circle" : rule.decision === "REQUIRE_APPROVAL" ? "warning" : "cancel"}
                  </span>
                  <div>
                    <span className="font-mono font-semibold">{rule.rule_name}</span>
                    {rule.reason_code && (
                      <span className="ml-2 px-1.5 py-0.2 rounded text-[10px] font-mono bg-black/40 text-slate-400 border border-slate-700">
                        {rule.reason_code}
                      </span>
                    )}
                    {rule.details && (
                      <div className="text-[11px] text-slate-400 mt-1 font-mono break-all">
                        {JSON.stringify(rule.details)}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Human Review Action Controls (if pending approval) */}
          {(selectedProposal?.state === "PENDING_APPROVAL" ||
            activeRun?.state === "PENDING_APPROVAL") && (
            <div className="p-4 rounded-xl bg-amber-950/20 border border-amber-500/30 space-y-3">
              <div className="flex items-center gap-2 text-xs font-bold text-amber-300 font-mono">
                <span className="material-symbols-outlined text-base">gavel</span>
                Human Manager Approval Gate
              </div>

              <input
                type="text"
                value={approvalReason}
                onChange={(e) => setApprovalReason(e.target.value)}
                placeholder="Optional review rationale or audit note (e.g. 'Approved for Q3 compute budget')"
                className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-amber-500"
              />

              <div className="flex items-center gap-3">
                <button
                  onClick={() => handleApprove(selectedProposal?.id || activeRun!.proposal_id)}
                  disabled={isApproving || isRejecting}
                  className="flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-mono font-bold text-black bg-emerald-400 hover:bg-emerald-300 shadow-glow-emerald disabled:opacity-50 transition-all"
                >
                  <span className="material-symbols-outlined text-base">thumb_up</span>
                  <span>{isApproving ? "Approving..." : "Approve & Unlock Payment"}</span>
                </button>

                <button
                  onClick={() => handleReject(selectedProposal?.id || activeRun!.proposal_id)}
                  disabled={isApproving || isRejecting}
                  className="flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-mono font-medium text-rose-300 hover:text-rose-100 bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/30 disabled:opacity-50 transition-all"
                >
                  <span className="material-symbols-outlined text-base">thumb_down</span>
                  <span>{isRejecting ? "Rejecting..." : "Reject Proposal"}</span>
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Razorpay Test Mode Checkout Modal */}
      {showCheckoutModal && checkoutData && (
        <RazorpayModal
          checkoutData={checkoutData}
          onSuccess={async () => {
            setShowCheckoutModal(false);
            if (selectedProposal) {
              const propRes = await api.getProposal(selectedProposal.id);
              setSelectedProposal(propRes);
            }
            onActionComplete();
          }}
          onClose={() => setShowCheckoutModal(false)}
        />
      )}
    </div>
  );
}
