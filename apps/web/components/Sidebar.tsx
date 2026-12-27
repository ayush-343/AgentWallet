"use client";

import React from "react";
import { Policy } from "../types";

export type NavTab = "overview" | "procurement" | "agent_keys" | "policy" | "audit";

interface SidebarProps {
  activeTab: NavTab;
  setActiveTab: (tab: NavTab) => void;
  isCollapsed: boolean;
  setIsCollapsed: (collapsed: boolean) => void;
  activePolicy: Policy | null;
  pendingApprovalsCount: number;
  onResetDemo?: () => void;
  paymentsSimulated: boolean;
  onOpenGuide?: () => void;
  isResetting: boolean;
}

export function Sidebar({
  activeTab,
  setActiveTab,
  isCollapsed,
  setIsCollapsed,
  activePolicy,
  pendingApprovalsCount,
  onResetDemo,
  paymentsSimulated,
  onOpenGuide,
  isResetting,
}: SidebarProps) {

  const navItems: { id: NavTab; label: string; icon: string; badge?: number }[] = [
    { id: "overview", label: "Overview & Budgets", icon: "dashboard" },
    {
      id: "procurement",
      label: "Agent Procurement",
      icon: "smart_toy",
      badge: pendingApprovalsCount > 0 ? pendingApprovalsCount : undefined,
    },
    { id: "agent_keys", label: "Agent API Keys", icon: "key" },
    { id: "policy", label: "Policy & Envelopes", icon: "policy" },
    { id: "audit", label: "Audit Trail", icon: "receipt_long" },
  ];

  return (
    <aside
      className={`fixed top-0 left-0 bottom-0 z-40 flex flex-col bg-[#0A0F1D]/95 backdrop-blur-xl border-r border-slate-800/80 transition-all duration-300 ${
        isCollapsed ? "w-20" : "w-64"
      }`}
    >
      {/* Brand Header */}
      <div className="flex items-center justify-between h-16 px-4 border-b border-slate-800/60">
        <div className="flex items-center gap-3 overflow-hidden">
          <div className="relative flex items-center justify-center w-10 h-10 rounded-xl bg-gradient-to-br from-cyan-500/20 via-blue-600/20 to-purple-600/20 border border-cyan-500/30 shadow-glow text-cyan-400 shrink-0">
            <span className="material-symbols-outlined text-2xl font-bold">
              account_balance_wallet
            </span>
            <span className="absolute -top-0.5 -right-0.5 w-2.5 h-2.5 bg-cyan-400 rounded-full animate-ping" />
            <span className="absolute -top-0.5 -right-0.5 w-2.5 h-2.5 bg-cyan-400 rounded-full shadow-[0_0_8px_#4cd7f6]" />
          </div>
          {!isCollapsed && (
            <div className="flex flex-col truncate">
              <span className="font-bold text-sm tracking-tight text-slate-100 flex items-center gap-1.5">
                AgentWallet
                <span className="text-[10px] uppercase font-mono px-1.5 py-0.2 rounded bg-cyan-500/10 text-cyan-400 border border-cyan-500/20">
                  v2.1
                </span>
              </span>
              <span className="text-[11px] text-slate-400 truncate">
                Financial Control Plane
              </span>
            </div>
          )}
        </div>

        <button
          onClick={() => setIsCollapsed(!isCollapsed)}
          className="p-1.5 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-slate-800/60 transition-colors"
          title={isCollapsed ? "Expand Sidebar" : "Collapse Sidebar"}
        >
          <span className="material-symbols-outlined text-xl">
            {isCollapsed ? "menu" : "menu_open"}
          </span>
        </button>
      </div>

      {/* Navigation List */}
      <div className="flex-1 py-4 px-3 space-y-1.5 overflow-y-auto">
        <div className="px-2 mb-2">
          {!isCollapsed ? (
            <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400 font-mono">
              Navigation
            </p>
          ) : (
            <div className="h-2" />
          )}
        </div>

        {navItems.map((item) => {
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => setActiveTab(item.id)}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all group relative ${
                isActive
                  ? "bg-gradient-to-r from-cyan-500/15 via-blue-500/10 to-transparent text-cyan-300 border border-cyan-500/30 shadow-[0_0_15px_-3px_rgba(76,215,246,0.15)]"
                  : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/50 border border-transparent"
              }`}
              title={isCollapsed ? item.label : undefined}
            >
              <span
                className={`material-symbols-outlined shrink-0 text-xl transition-transform group-hover:scale-110 ${
                  isActive ? "text-cyan-400 fill" : "text-slate-400"
                }`}
              >
                {item.icon}
              </span>

              {!isCollapsed && (
                <span className="truncate flex-1 text-left">{item.label}</span>
              )}

              {item.badge !== undefined && (
                <span
                  className={`${
                    isCollapsed
                      ? "absolute top-1 right-1 w-4 h-4 text-[10px]"
                      : "px-2 py-0.5 text-xs"
                  } flex items-center justify-center font-mono font-bold rounded-full bg-amber-500/20 text-amber-300 border border-amber-500/40 animate-pulse`}
                >
                  {item.badge}
                </span>
              )}

              {isActive && (
                <span className="absolute left-0 top-2 bottom-2 w-1 bg-cyan-400 rounded-r-full shadow-[0_0_8px_#4cd7f6]" />
              )}
            </button>
          );
        })}
      </div>

      {/* Active Policy Status Box */}
      <div className="p-3 border-t border-slate-800/60 bg-[#070B14]/40">
        {!isCollapsed ? (
          <div className="p-3 rounded-xl bg-slate-900/80 border border-slate-800 flex flex-col gap-2">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-mono text-slate-400 flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                POLICY ENGINE
              </span>
              <span className="text-[10px] font-mono text-slate-300 bg-slate-800 px-1.5 py-0.5 rounded">
                {activePolicy ? `v${activePolicy.version} ACTIVE` : "NONE"}
              </span>
            </div>
            <p className="text-xs font-medium text-slate-200 truncate">
              {activePolicy?.name ?? "No active policy"}
            </p>
            <div className="flex items-center justify-between text-[11px] text-slate-400 pt-1 border-t border-slate-800/60">
              <span>Payments</span>
              <span className="text-cyan-400 font-semibold">
                {paymentsSimulated ? "Simulated" : "Razorpay test"}
              </span>
            </div>
          </div>
        ) : (
          <div className="flex justify-center" title="Policy Engine Active">
            <span className="w-3 h-3 rounded-full bg-emerald-400 animate-pulse shadow-[0_0_8px_#10b981]" />
          </div>
        )}

        {/* Quickstart Guide Button */}
        {onOpenGuide && (
          <button
            onClick={onOpenGuide}
            className={`mt-2 w-full flex items-center justify-center gap-2 py-2 px-3 rounded-xl text-xs font-mono font-medium transition-all ${
              isCollapsed ? "p-2" : ""
            } bg-cyan-500/10 hover:bg-cyan-500/20 text-cyan-300 border border-cyan-500/30 hover:border-cyan-500/50`}
            title="Open Agent & Razorpay Walkthrough Guide"
          >
            <span className="material-symbols-outlined text-base text-cyan-400">
              menu_book
            </span>
            {!isCollapsed && <span>Quickstart Guide</span>}
          </button>
        )}

        {/* Reset demo: only offered in demo mode */}
        {onResetDemo && (
          <button
            onClick={onResetDemo}
            disabled={isResetting}
            className={`mt-1.5 w-full flex items-center justify-center gap-2 py-2 px-3 rounded-xl text-xs font-mono font-medium transition-all ${
              isCollapsed ? "p-2" : ""
            } bg-rose-500/10 hover:bg-rose-500/20 text-rose-300 border border-rose-500/30 hover:border-rose-500/50 disabled:opacity-50`}
            title="Delete everything and load the demo data again"
          >

            <span
              className={`material-symbols-outlined text-base ${
                isResetting ? "animate-spin" : ""
              }`}
            >
              restart_alt
            </span>
            {!isCollapsed && (
              <span>{isResetting ? "Resetting..." : "Reset demo"}</span>
            )}
          </button>
        )}

      </div>
    </aside>
  );
}
