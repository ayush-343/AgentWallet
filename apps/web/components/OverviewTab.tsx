"use client";

import React from "react";
import { BudgetState, Policy, ProposalDetail } from "../types";
import { NavTab } from "./Sidebar";

interface OverviewTabProps {
  activePolicy: Policy | null;
  budgetState: BudgetState | null;
  proposals: ProposalDetail[];
  onNavigateTab: (tab: NavTab) => void;
  onOpenProposal: (proposal: ProposalDetail) => void;
}

export function OverviewTab({
  activePolicy,
  budgetState,
  proposals,
  onNavigateTab,
  onOpenProposal,
}: OverviewTabProps) {
  const totalLimitInr = (budgetState?.total_limit_paise ?? activePolicy?.total_limit_paise ?? 0) / 100;
  const availableInr = (budgetState?.available_budget_paise ?? 0) / 100;
  const reservedInr = (budgetState?.total_reserved_paise ?? 0) / 100;
  const capturedInr = (budgetState?.total_captured_paise ?? 0) / 100;
  const dailySpentInr = (budgetState?.daily_spent_paise ?? 0) / 100;
  const dailyLimitInr = (budgetState?.daily_limit_paise ?? activePolicy?.daily_limit_paise ?? 0) / 100;

  const totalCommittedInr = reservedInr + capturedInr;
  const totalSpentPercent = totalLimitInr > 0 ? Math.min(100, Math.round((totalCommittedInr / totalLimitInr) * 100)) : 0;
  const dailySpentPercent = dailyLimitInr > 0 ? Math.min(100, Math.round((dailySpentInr / dailyLimitInr) * 100)) : 0;

  const envelopes = budgetState?.envelopes ?? activePolicy?.envelopes ?? [];

  return (
    <div className="space-y-6">
      {/* 1. Top Executive KPI Metric Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Total Budget */}
        <div className="p-4 rounded-2xl bg-gradient-to-b from-[#0C2340]/90 to-[#0A1628]/90 border border-slate-800/80 shadow-lg relative overflow-hidden group">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono text-slate-400 uppercase tracking-wider">
              Total Budget
            </span>
            <div className="w-8 h-8 rounded-lg bg-blue-500/10 text-blue-400 border border-blue-500/20 flex items-center justify-center">
              <span className="material-symbols-outlined text-lg">account_balance</span>
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-2xl font-bold font-mono text-slate-100">
              ₹{totalLimitInr.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
            </span>
            <span className="text-xs text-slate-400 font-mono">INR</span>
          </div>
          <div className="mt-3 flex items-center justify-between text-[11px] text-slate-400 pt-2 border-t border-slate-800/60">
            <span>Policy: {activePolicy?.name ?? "Engineering & Procurement"}</span>
            <span className="font-mono text-cyan-400 font-semibold">v{activePolicy?.version ?? 1}</span>
          </div>
        </div>

        {/* Liquid Available */}
        <div className="p-4 rounded-2xl bg-gradient-to-b from-[#0C2340]/90 to-[#0A1628]/90 border border-cyan-500/30 shadow-glow relative overflow-hidden group">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono text-cyan-300 uppercase tracking-wider flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-cyan-400 shadow-[0_0_6px_#4cd7f6] animate-pulse" />
              Available Liquid
            </span>
            <div className="w-8 h-8 rounded-lg bg-cyan-500/10 text-cyan-400 border border-cyan-500/20 flex items-center justify-center">
              <span className="material-symbols-outlined text-lg">savings</span>
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-2xl font-bold font-mono text-cyan-300">
              ₹{availableInr.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
            </span>
            <span className="text-xs text-cyan-400/80 font-mono">
              ({100 - totalSpentPercent}% free)
            </span>
          </div>
          <div className="mt-3 w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
            <div
              className="bg-gradient-to-r from-cyan-400 to-blue-500 h-1.5 rounded-full transition-all duration-500"
              style={{ width: `${100 - totalSpentPercent}%` }}
            />
          </div>
        </div>

        {/* Reserved (In-Flight) */}
        <div className="p-4 rounded-2xl bg-gradient-to-b from-[#0C2340]/90 to-[#0A1628]/90 border border-slate-800/80 shadow-lg relative overflow-hidden group">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono text-slate-400 uppercase tracking-wider">
              In-Flight Reserved
            </span>
            <div className="w-8 h-8 rounded-lg bg-amber-500/10 text-amber-400 border border-amber-500/20 flex items-center justify-center">
              <span className="material-symbols-outlined text-lg">hourglass_top</span>
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-2xl font-bold font-mono text-amber-300">
              ₹{reservedInr.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
            </span>
            <span className="text-xs text-amber-400/80 font-mono">Locks Active</span>
          </div>
          <div className="mt-3 flex items-center justify-between text-[11px] text-slate-400 pt-2 border-t border-slate-800/60">
            <span>Concurrency Lock:</span>
            <span className="font-mono text-amber-300 font-medium">Atomic Safe</span>
          </div>
        </div>

        {/* Settled Spend */}
        <div className="p-4 rounded-2xl bg-gradient-to-b from-[#0C2340]/90 to-[#0A1628]/90 border border-slate-800/80 shadow-lg relative overflow-hidden group">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono text-slate-400 uppercase tracking-wider">
              Settled Spend
            </span>
            <div className="w-8 h-8 rounded-lg bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 flex items-center justify-center">
              <span className="material-symbols-outlined text-lg">check_circle</span>
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-2xl font-bold font-mono text-emerald-400">
              ₹{capturedInr.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
            </span>
            <span className="text-xs text-emerald-400/80 font-mono">Paid</span>
          </div>
          <div className="mt-3 flex items-center justify-between text-[11px] text-slate-400 pt-2 border-t border-slate-800/60">
            <span>Daily Velocity:</span>
            <span className="font-mono text-slate-300">
              ₹{dailySpentInr} / ₹{dailyLimitInr} ({dailySpentPercent}%)
            </span>
          </div>
        </div>
      </div>

      {/* 2. Category Envelopes Section */}
      <div className="p-6 rounded-2xl bg-[#0C2340]/60 border border-slate-800/90 shadow-xl backdrop-blur-md">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-800/80">
          <div>
            <h3 className="text-base font-bold text-slate-100 flex items-center gap-2">
              <span className="material-symbols-outlined text-cyan-400">mail</span>
              Category Spend Envelopes
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Autonomous agents can spend within category envelopes without manual manager approval
            </p>
          </div>
          <button
            onClick={() => onNavigateTab("policy")}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium text-cyan-300 bg-cyan-500/10 hover:bg-cyan-500/20 border border-cyan-500/30 transition-colors w-fit"
          >
            <span className="material-symbols-outlined text-base">tune</span>
            Configure Envelopes
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-5">
          {envelopes.map((env) => {
            const allocatedInr = (env.allocated_paise || 0) / 100;
            const spentInr = (env.spent_paise || 0) / 100;
            const reservedEnvInr = (env.reserved_paise || 0) / 100;
            const availableEnvInr = env.available_paise !== undefined ? env.available_paise / 100 : Math.max(0, allocatedInr - spentInr - reservedEnvInr);
            const committedInr = spentInr + reservedEnvInr;
            const usagePercent = allocatedInr > 0 ? Math.min(100, Math.round((committedInr / allocatedInr) * 100)) : 0;
            const autoApproveInr = (env.auto_approve_threshold_paise || 0) / 100;
            const perTxInr = (env.per_tx_limit_paise || 0) / 100;

            let iconName = "folder";
            let iconColor = "text-cyan-400 bg-cyan-500/10 border-cyan-500/20";
            if (env.category_code === "cloud_compute") {
              iconName = "cloud_sync";
              iconColor = "text-blue-400 bg-blue-500/10 border-blue-500/20";
            } else if (env.category_code === "saas_subscriptions") {
              iconName = "api";
              iconColor = "text-purple-400 bg-purple-500/10 border-purple-500/20";
            } else if (env.category_code === "office_supplies") {
              iconName = "inventory_2";
              iconColor = "text-amber-400 bg-amber-500/10 border-amber-500/20";
            }

            return (
              <div
                key={env.category_code}
                className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 hover:border-cyan-500/30 transition-all flex flex-col justify-between group"
              >
                <div>
                  <div className="flex items-start justify-between">
                    <div className="flex items-center gap-2.5">
                      <div className={`w-9 h-9 rounded-lg ${iconColor} border flex items-center justify-center`}>
                        <span className="material-symbols-outlined text-xl">{iconName}</span>
                      </div>
                      <div>
                        <h4 className="text-sm font-semibold text-slate-100 group-hover:text-cyan-300 transition-colors">
                          {env.name}
                        </h4>
                        <span className="text-[10px] font-mono text-slate-400">
                          {env.category_code}
                        </span>
                      </div>
                    </div>

                    <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded-full bg-slate-800 text-slate-300 border border-slate-700">
                      {env.recurring_period || "Monthly"}
                    </span>
                  </div>

                  <div className="mt-4">
                    <div className="flex items-baseline justify-between text-xs">
                      <span className="text-slate-400">Available Liquid:</span>
                      <span className="font-mono font-bold text-slate-100 text-sm">
                        ₹{availableEnvInr.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                      </span>
                    </div>

                    <div className="mt-2 w-full bg-slate-800 rounded-full h-2 overflow-hidden">
                      <div
                        className={`h-2 rounded-full transition-all duration-500 ${
                          usagePercent > 85
                            ? "bg-rose-500"
                            : usagePercent > 50
                            ? "bg-amber-500"
                            : "bg-cyan-400"
                        }`}
                        style={{ width: `${usagePercent}%` }}
                      />
                    </div>

                    <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-400 font-mono">
                      <span>Spent: ₹{committedInr.toFixed(0)}</span>
                      <span>Allocated: ₹{allocatedInr.toFixed(0)} ({usagePercent}%)</span>
                    </div>
                  </div>
                </div>

                <div className="mt-4 pt-3 border-t border-slate-800/80 flex flex-col gap-1 text-[11px]">
                  <div className="flex items-center justify-between text-slate-400">
                    <span>Auto-Approve Cap:</span>
                    <span className="font-mono text-emerald-400 font-medium">≤ ₹{autoApproveInr}</span>
                  </div>
                  <div className="flex items-center justify-between text-slate-400">
                    <span>Max Per Tx:</span>
                    <span className="font-mono text-slate-300">₹{perTxInr}</span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* 3. Recent Activity Feed & Autonomous Trigger Banner */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Activity Feed */}
        <div className="lg:col-span-2 p-5 rounded-2xl bg-[#0C2340]/60 border border-slate-800/90 shadow-xl backdrop-blur-md flex flex-col">
          <div className="flex items-center justify-between pb-3 border-b border-slate-800/80">
            <h3 className="text-sm font-bold text-slate-100 flex items-center gap-2">
              <span className="material-symbols-outlined text-cyan-400">history</span>
              Recent Autonomous Transactions
            </h3>
            <button
              onClick={() => onNavigateTab("procurement")}
              className="text-xs font-mono text-cyan-400 hover:text-cyan-300 transition-colors flex items-center gap-1"
            >
              View All Proposals
              <span className="material-symbols-outlined text-sm">chevron_right</span>
            </button>
          </div>

          <div className="mt-3 space-y-2.5 flex-1">
            {proposals.length === 0 ? (
              <div className="py-8 text-center text-slate-400 text-xs flex flex-col items-center gap-2">
                <span className="material-symbols-outlined text-3xl text-slate-600">
                  receipt_long
                </span>
                No agent procurement runs yet. Trigger a simulated run to get started!
              </div>
            ) : (
              proposals.slice(0, 5).map((prop) => {
                const itemSnapshot = prop.item_snapshot || {};
                const amountInr = (prop.amount_paise || 0) / 100;
                let stateBadge = "bg-slate-800 text-slate-300 border-slate-700";
                if (prop.state === "PAID" || prop.state === "APPROVED") {
                  stateBadge = "bg-emerald-500/15 text-emerald-300 border-emerald-500/30";
                } else if (prop.state === "PENDING_APPROVAL") {
                  stateBadge = "bg-amber-500/15 text-amber-300 border-amber-500/30 animate-pulse";
                } else if (prop.state === "DENIED" || prop.state === "REJECTED") {
                  stateBadge = "bg-rose-500/15 text-rose-300 border-rose-500/30";
                }

                return (
                  <div
                    key={prop.id}
                    onClick={() => onOpenProposal(prop)}
                    className="p-3 rounded-xl bg-slate-900/60 border border-slate-800/80 hover:border-slate-700 transition-all flex items-center justify-between gap-3 cursor-pointer group"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="w-8 h-8 rounded-lg bg-slate-800 text-cyan-400 flex items-center justify-center shrink-0">
                        <span className="material-symbols-outlined text-base">
                          {itemSnapshot.category === "cloud_compute" ? "cloud" : "shopping_bag"}
                        </span>
                      </div>
                      <div className="min-w-0">
                        <p className="text-xs font-semibold text-slate-100 truncate group-hover:text-cyan-300 transition-colors">
                          {itemSnapshot.name || prop.catalog_item_id}
                        </p>
                        <p className="text-[11px] text-slate-400 truncate">
                          {itemSnapshot.merchant_name || "Verified Merchant"} • {prop.purpose_snapshot}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-3 shrink-0">
                      <div className="text-right">
                        <span className="text-xs font-bold font-mono text-slate-100">
                          ₹{amountInr.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
                        </span>
                        <div className="text-[10px] text-slate-400 font-mono">
                          {new Date(prop.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                        </div>
                      </div>
                      <span className={`px-2 py-0.5 text-[10px] font-mono font-semibold rounded-full border ${stateBadge}`}>
                        {prop.state}
                      </span>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Quick Launch Agent Card */}
        <div className="p-5 rounded-2xl bg-gradient-to-br from-[#0C2340] via-[#0D1F38] to-[#12192B] border border-cyan-500/30 shadow-glow flex flex-col justify-between">
          <div>
            <div className="w-10 h-10 rounded-xl bg-cyan-500/20 text-cyan-300 border border-cyan-500/30 flex items-center justify-center mb-3">
              <span className="material-symbols-outlined text-2xl">smart_toy</span>
            </div>
            <h4 className="text-base font-bold text-slate-100">
              Autonomous Agent Sandbox
            </h4>
            <p className="text-xs text-slate-300 mt-1 leading-relaxed">
              Test real-time AI Agent spending within deterministic guardrails, simulate price spikes, and inspect policy rule trees.
            </p>
          </div>

          <div className="mt-5 space-y-2">
            <button
              onClick={() => onNavigateTab("procurement")}
              className="w-full py-2.5 px-4 rounded-xl text-xs font-bold font-mono tracking-wide text-black bg-gradient-to-r from-cyan-400 to-blue-400 hover:from-cyan-300 hover:to-blue-300 shadow-[0_0_20px_rgba(76,215,246,0.3)] transition-all flex items-center justify-center gap-2"
            >
              <span>Launch Agent Procurement</span>
              <span className="material-symbols-outlined text-base">arrow_forward</span>
            </button>

            <button
              onClick={() => onNavigateTab("agent_keys")}
              className="w-full py-2 px-4 rounded-xl text-xs font-mono text-slate-300 hover:text-slate-100 bg-slate-900/60 hover:bg-slate-800/80 border border-slate-700/80 transition-all flex items-center justify-center gap-1.5"
            >
              <span className="material-symbols-outlined text-sm">key</span>
              <span>Manage Agent API Keys</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
