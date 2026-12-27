"use client";

import React, { useState } from "react";
import { api } from "../lib/api";
import { rupees } from "../lib/rules";
import { stateLabel, stateStyle } from "../lib/states";
import {
  AgentApiKey,
  CheckoutResponse,
  Policy,
  ProposalDetail,
} from "../types";
import { RazorpayModal } from "./RazorpayModal";
import { RuleTrace } from "./RuleTrace";

interface AgentProcurementTabProps {
  activePolicy: Policy | null;
  agentKeys: AgentApiKey[];
  proposals: ProposalDetail[];
  onActionComplete: () => void;
  initialSelectedProposal?: ProposalDetail | null;
}

const PRESET_PROMPTS = [
  {
    label: "AWS EC2 compute, ₹1,500",
    prompt: "Provision AWS EC2 compute instances for model training workloads",
    desc: "Within every limit: approved automatically",
  },
  {
    label: "OpenAI API credits, ₹700",
    prompt: "Procure OpenAI API model inference credits for production service",
    desc: "Within every limit: approved automatically",
  },
  {
    label: "Burst GPU hours, ₹1,800",
    prompt: "Reserve burst GPU capacity for tonight's training job",
    desc: "44% above its usual price: waits for you",
  },
  {
    label: "Steelcase chair, ₹4,500",
    prompt: "Order Steelcase ergonomic chair for workstation setup",
    desc: "Over the automatic limit: waits for you",
  },
  {
    label: "HP printing paper, ₹800",
    prompt: "Order HP multi-purpose printing paper for office operations",
    desc: "Within every limit: approved automatically",
  },
  {
    label: "Casino chips, ₹1,000",
    prompt: "Buy VIP casino poker chips set for gaming night",
    desc: "Gambling is blocked: denied",
  },
];

/** States with money set aside and no payment yet. */
const PAYABLE = ["APPROVED", "CHECKOUT_CREATED", "PAYMENT_FAILED"];

function payLabel(state: string): string {
  if (state === "PAYMENT_FAILED") return "Try the payment again";
  if (state === "APPROVED") return "Pay";
  return "Continue payment";
}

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
  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [selectedProposal, setSelectedProposal] = useState<ProposalDetail | null>(
    initialSelectedProposal || null
  );
  const [approvalReason, setApprovalReason] = useState("");
  const [isApproving, setIsApproving] = useState(false);
  const [isRejecting, setIsRejecting] = useState(false);

  // Checkout modal
  const [checkoutData, setCheckoutData] = useState<CheckoutResponse | null>(null);
  const [isCreatingCheckout, setIsCreatingCheckout] = useState(false);

  const handleRunAgent = async (promptToRun?: string) => {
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
        selectedKeyId || undefined
      );
      setSelectedProposal(await api.getProposal(runRes.proposal_id));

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
      await api.approveProposal(propId, approvalReason || "Approved in the dashboard");
      const propRes = await api.getProposal(propId);
      setSelectedProposal(propRes);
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
      await api.rejectProposal(propId, approvalReason || "Rejected in the dashboard");
      const propRes = await api.getProposal(propId);
      setSelectedProposal(propRes);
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
      setCheckoutData(await api.createCheckout(propId));
    } catch (err: any) {
      setErrorMsg(err.message || "Could not start the payment");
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
              Ask an agent to buy something
            </h3>
            <div className="flex items-center gap-2">
              <label htmlFor="read-by" className="text-xs text-slate-400 whitespace-nowrap">Read by:</label>
              <select
                id="read-by"
                value={provider}
                onChange={(e) => setProvider(e.target.value as any)}
                className="bg-slate-900 border border-slate-800 rounded-lg px-2 py-1 text-xs font-mono text-cyan-300 focus:outline-none focus:border-cyan-500"
              >
                <option value="deterministic">Keyword matching (offline)</option>
                <option value="ollama">Local model (Ollama)</option>
              </select>
            </div>
          </div>

          {/* Quick Preset Badges */}
          <div>
            <span className="text-xs font-semibold text-slate-300">Try a purchase</span>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 mt-1.5">
              {PRESET_PROMPTS.map((preset, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => {
                    setRequestText(preset.prompt);
                    handleRunAgent(preset.prompt);
                  }}
                  disabled={isLoading}
                  className="p-2.5 rounded-xl bg-slate-900/80 hover:bg-slate-800/90 disabled:opacity-50 border border-slate-800 hover:border-cyan-500/40 text-left transition-all group"
                >
                  <div className="text-xs font-semibold text-slate-200 group-hover:text-cyan-300 transition-colors">
                    {preset.label}
                  </div>
                  <div className="text-[11px] text-slate-400 mt-0.5">{preset.desc}</div>
                </button>
              ))}
            </div>
          </div>

          {/* Natural Language Prompt Input */}
          <div className="space-y-2">
            <label htmlFor="request" className="block text-xs font-semibold text-slate-300">
              Or describe a purchase
            </label>
            <div className="relative">
              <textarea
                id="request"
                rows={3}
                value={requestText}
                onChange={(e) => setRequestText(e.target.value)}
                placeholder="e.g. Purchase 5 licenses of GitHub Enterprise for engineering team"
                className="w-full p-3 rounded-xl bg-slate-950/80 border border-slate-800 focus:border-cyan-500 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:ring-1 focus:ring-cyan-500 font-sans resize-none"
              />
            </div>
          </div>

          {/* Which agent is asking, and the run button */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-2">
            <div className="min-w-0 text-xs">
              {/* Agent Key Scope Selector */}
              <div className="flex items-center gap-2">
                <label htmlFor="buying-as" className="text-slate-400 whitespace-nowrap">
                  Buying as:
                </label>
                <select
                  id="buying-as"
                  value={selectedKeyId}
                  onChange={(e) => setSelectedKeyId(e.target.value)}
                  className="min-w-0 truncate bg-slate-900 border border-slate-800 rounded-lg px-2.5 py-1 text-xs text-slate-200 focus:outline-none focus:border-cyan-500"
                >
                  <option value="">You (no agent key)</option>
                  {agentKeys.map((k) => (
                    <option key={k.id} value={k.id}>
                      {k.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <button
              onClick={() => handleRunAgent()}
              disabled={isLoading || !requestText.trim()}
              className="flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl text-xs font-mono font-bold text-black bg-gradient-to-r from-cyan-400 to-blue-400 hover:from-cyan-300 hover:to-blue-300 shadow-glow disabled:opacity-50 transition-all shrink-0"
            >
              <span className={`material-symbols-outlined text-base ${isLoading ? "animate-spin" : ""}`}>
                {isLoading ? "sync" : "bolt"}
              </span>
              <span>{isLoading ? "Checking the policy..." : "Run agent"}</span>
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
                  Nothing is waiting for you.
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
            The policy engine decides, never the model. Only you can approve these.
          </div>
        </div>
      </div>

      {/* 2. The selected purchase: decision, reasons, checks, payment */}
      {selectedProposal && (
        <div className="p-6 rounded-2xl bg-[#0C2340]/60 border border-slate-800/90 shadow-2xl backdrop-blur-md space-y-5 animate-in fade-in duration-300">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-slate-800/80">
            <div>
              <div className="flex flex-wrap items-center gap-3">
                <h4 className="text-base font-bold text-slate-100">
                  {selectedProposal.item_snapshot.name}
                </h4>
                <span
                  className={`px-2.5 py-0.5 rounded-full text-xs font-semibold border ${stateStyle(
                    selectedProposal.state
                  )}`}
                >
                  {stateLabel(selectedProposal.state)}
                </span>
              </div>
              <p className="text-xs text-slate-400 mt-1">
                From <span className="text-slate-200">{selectedProposal.item_snapshot.merchant_name}</span>
              </p>
            </div>

            <div className="flex items-center gap-4">
              <div className="text-xl font-bold font-mono text-cyan-300">
                {rupees(selectedProposal.amount_paise)}
              </div>

              {PAYABLE.includes(selectedProposal.state) && (
                <button
                  onClick={() => handleInitiateCheckout(selectedProposal.id)}
                  disabled={isCreatingCheckout}
                  className="flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs font-bold text-black bg-emerald-400 hover:bg-emerald-300 disabled:opacity-50 transition-colors"
                >
                  <span className="material-symbols-outlined text-base">credit_card</span>
                  <span>{isCreatingCheckout ? "Opening..." : payLabel(selectedProposal.state)}</span>
                </button>
              )}

              {selectedProposal.state === "PAID" && (
                <div className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 text-xs font-semibold">
                  <span className="material-symbols-outlined text-base">verified</span>
                  {selectedProposal.payment?.simulated ? "Paid (simulated)" : "Paid through Razorpay"}
                </div>
              )}
            </div>
          </div>

          {selectedProposal.state === "PAYMENT_FAILED" && (
            <p
              role="alert"
              className="p-3 rounded-xl bg-rose-950/40 border border-rose-500/40 text-xs text-rose-200"
            >
              The payment failed, so the money set aside for it is back in the budget. Trying again
              checks the budget first.
            </p>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5 text-sm">
            <div className="space-y-1.5">
              <h5 className="font-bold text-slate-200">Why this decision</h5>
              {(selectedProposal.evaluation?.explanations ?? []).map((reason) => (
                <p key={reason} className="text-slate-300 leading-relaxed">
                  {reason}
                </p>
              ))}
            </div>
            <div className="space-y-1.5">
              <h5 className="font-bold text-slate-200">What the agent said</h5>
              <p className="text-slate-300 leading-relaxed">{selectedProposal.agent_rationale}</p>
            </div>
          </div>

          <RuleTrace rules={selectedProposal.evaluation?.rule_trace ?? []} />

          {/* Human Review Action Controls (if pending approval) */}
          {selectedProposal.state === "PENDING_APPROVAL" && (
            <div className="p-4 rounded-xl bg-amber-950/20 border border-amber-500/30 space-y-3">
              <label
                htmlFor="approval-note"
                className="flex items-center gap-2 text-sm font-bold text-amber-300"
              >
                <span className="material-symbols-outlined text-base">gavel</span>
                Your decision
              </label>

              <input
                id="approval-note"
                type="text"
                value={approvalReason}
                onChange={(e) => setApprovalReason(e.target.value)}
                placeholder="Note for the audit log (optional)"
                className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-amber-500"
              />

              <div className="flex items-center gap-3">
                <button
                  onClick={() => handleApprove(selectedProposal.id)}
                  disabled={isApproving || isRejecting}
                  className="flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-mono font-bold text-black bg-emerald-400 hover:bg-emerald-300 shadow-glow-emerald disabled:opacity-50 transition-all"
                >
                  <span className="material-symbols-outlined text-base">thumb_up</span>
                  <span>{isApproving ? "Approving..." : "Approve"}</span>
                </button>

                <button
                  onClick={() => handleReject(selectedProposal.id)}
                  disabled={isApproving || isRejecting}
                  className="flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-mono font-medium text-rose-300 hover:text-rose-100 bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/30 disabled:opacity-50 transition-all"
                >
                  <span className="material-symbols-outlined text-base">thumb_down</span>
                  <span>{isRejecting ? "Rejecting..." : "Reject"}</span>
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {checkoutData && (
        <RazorpayModal
          checkoutData={checkoutData}
          onFinished={async () => {
            setCheckoutData(null);
            setSelectedProposal(await api.getProposal(checkoutData.proposal_id));
            onActionComplete();
          }}
          onClose={() => setCheckoutData(null)}
        />
      )}
    </div>
  );
}
