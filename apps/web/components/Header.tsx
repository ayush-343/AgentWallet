"use client";

import React, { useState } from "react";
import { BudgetState, Policy, UserProfile } from "../types";
import { NavTab } from "./Sidebar";

interface HeaderProps {
  activeTab: NavTab;
  activePolicy: Policy | null;
  budgetState: BudgetState | null;
  userProfile?: UserProfile | null;
  onRefresh: () => void;
  onOpenGuide: () => void;
  onStartNewSetup: () => void;
  isLoading: boolean;
}

export function Header({
  activeTab,
  activePolicy,
  budgetState,
  userProfile,
  onRefresh,
  onOpenGuide,
  onStartNewSetup,
  isLoading,
}: HeaderProps) {
  const [showProfileMenu, setShowProfileMenu] = useState(false);

  const tabTitles: Record<NavTab, { title: string; subtitle: string; icon: string }> = {
    overview: {
      title: "Overview & Category Budgets",
      subtitle: "Live dual-ledger tracking, envelope allocations, and spending velocity",
      icon: "dashboard",
    },
    procurement: {
      title: "Agent Procurement & Approval Engine",
      subtitle: "Autonomous agent execution, deterministic rule traces, and human reviews",
      icon: "smart_toy",
    },
    agent_keys: {
      title: "Agent API Keys & Scoped Credentials",
      subtitle: "Provision scoped tokens for LangChain, AutoGen, Cursor, and Claude Desktop MCP",
      icon: "key",
    },
    policy: {
      title: "Policy Engine & Category Envelopes",
      subtitle: "Configure autonomous spending guardrails, recurring envelopes, and surge protection",
      icon: "policy",
    },
    audit: {
      title: "Immutable Ledger & Audit Trail",
      subtitle: "Cryptographically verifiable ledger events and Razorpay payment signatures",
      icon: "receipt_long",
    },
  };

  const currentTab = tabTitles[activeTab] || tabTitles.overview;

  const totalInr = (budgetState?.total_limit_paise ?? activePolicy?.total_limit_paise ?? 0) / 100;
  const availableInr = (budgetState?.available_budget_paise ?? 0) / 100;

  const displayName = userProfile?.display_name || "Corporate FinOps Lead";
  const userEmail = userProfile?.email || "admin@agentwallet.dev";
  const initials = displayName
    .split(" ")
    .map((n) => n[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

  return (
    <header className="sticky top-0 z-30 flex items-center justify-between h-16 px-6 bg-[#070B14]/85 backdrop-blur-xl border-b border-slate-800/80">
      {/* Left: Tab Title and Subtitle */}
      <div className="flex items-center gap-3">
        <div className="flex items-center justify-center w-9 h-9 rounded-xl bg-cyan-500/10 text-cyan-400 border border-cyan-500/20">
          <span className="material-symbols-outlined text-xl">{currentTab.icon}</span>
        </div>
        <div>
          <h2 className="text-base font-bold text-slate-100 tracking-tight flex items-center gap-2">
            {currentTab.title}
          </h2>
          <p className="text-[11px] text-slate-400 hidden sm:block">
            {currentTab.subtitle}
          </p>
        </div>
      </div>

      {/* Right: Wallet Balance Pill, Guide, Refresh, User Profile */}
      <div className="flex items-center gap-3">
        {/* Wallet Balance Pill */}
        <div className="flex items-center gap-3 px-3.5 py-1.5 rounded-xl bg-[#0C2340]/90 border border-cyan-500/20 shadow-glow text-xs">
          <div className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-cyan-400 shadow-[0_0_6px_#4cd7f6] animate-pulse" />
            <span className="text-slate-400 font-mono text-[11px]">LIQUID:</span>
            <span className="font-mono font-bold text-cyan-300">
              ₹{availableInr.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
            </span>
          </div>
          <span className="text-slate-600">/</span>
          <div className="text-slate-400 font-mono text-[11px]">
            ₹{totalInr.toLocaleString("en-IN", { minimumFractionDigits: 2 })} TOTAL
          </div>
        </div>

        {/* Integration Guide Button */}
        <button
          onClick={onOpenGuide}
          className="hidden md:flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-cyan-500/10 hover:bg-cyan-500/20 text-cyan-300 border border-cyan-500/30 text-xs font-semibold transition-all shadow-[0_0_10px_rgba(6,182,212,0.15)]"
          title="Open Agent & Razorpay Walkthrough Guide"
        >
          <span className="material-symbols-outlined text-sm">menu_book</span>
          <span>Quickstart Guide</span>
        </button>

        {/* Razorpay Test Mode Badge */}
        <div className="hidden lg:flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-amber-500/10 text-amber-300 border border-amber-500/30 text-[11px] font-mono font-semibold">
          <span className="w-1.5 h-1.5 rounded-full bg-amber-400 animate-ping" />
          RAZORPAY TEST MODE
        </div>

        {/* Refresh Button */}
        <button
          onClick={onRefresh}
          disabled={isLoading}
          className="flex items-center justify-center p-2 rounded-xl text-slate-400 hover:text-slate-100 hover:bg-slate-800/60 border border-slate-800 transition-colors disabled:opacity-50"
          title="Refresh Dashboard Data"
        >
          <span
            className={`material-symbols-outlined text-lg ${
              isLoading ? "animate-spin text-cyan-400" : ""
            }`}
          >
            refresh
          </span>
        </button>

        {/* User Profile & Menu */}
        <div className="relative pl-2 border-l border-slate-800">
          <button
            onClick={() => setShowProfileMenu(!showProfileMenu)}
            className="flex items-center gap-2 hover:opacity-90 transition-opacity"
            title="Account & Setup Options"
          >
            <div className="w-8 h-8 rounded-full bg-gradient-to-tr from-cyan-500 to-purple-600 p-[1.5px]">
              <div className="w-full h-full rounded-full bg-slate-950 flex items-center justify-center text-xs font-bold text-slate-200">
                {initials || "FC"}
              </div>
            </div>
            <div className="hidden lg:flex flex-col text-left">
              <span className="text-xs font-semibold text-slate-200 leading-none">
                {displayName}
              </span>
              <span className="text-[10px] font-mono text-cyan-400 leading-none mt-0.5">
                {userEmail}
              </span>
            </div>
            <span className="material-symbols-outlined text-slate-500 text-sm hidden lg:block">
              arrow_drop_down
            </span>
          </button>

          {/* Profile Dropdown Menu */}
          {showProfileMenu && (
            <div className="absolute right-0 mt-2 w-56 rounded-2xl bg-slate-900 border border-slate-800 shadow-2xl p-2 z-50 animate-fadeIn">
              <div className="px-3 py-2 border-b border-slate-800 text-xs">
                <div className="font-semibold text-slate-100">{displayName}</div>
                <div className="text-[10px] text-slate-400 truncate">{userEmail}</div>
                {userProfile?.organization && (
                  <div className="text-[10px] text-cyan-400 mt-0.5">{userProfile.organization}</div>
                )}
              </div>

              <div className="py-1 space-y-0.5">
                <button
                  onClick={() => {
                    setShowProfileMenu(false);
                    onOpenGuide();
                  }}
                  className="w-full px-3 py-2 rounded-xl text-left text-xs text-slate-300 hover:bg-slate-800 flex items-center gap-2 transition-colors"
                >
                  <span className="material-symbols-outlined text-sm text-cyan-400">menu_book</span>
                  <span>Agent Walkthrough</span>
                </button>

                <button
                  onClick={() => {
                    setShowProfileMenu(false);
                    onStartNewSetup();
                  }}
                  className="w-full px-3 py-2 rounded-xl text-left text-xs text-purple-300 hover:bg-purple-500/10 flex items-center gap-2 transition-colors"
                >
                  <span className="material-symbols-outlined text-sm">tune</span>
                  <span>New Wallet Setup</span>
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
