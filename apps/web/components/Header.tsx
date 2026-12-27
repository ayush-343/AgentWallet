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
  onSignOut: () => void;
  paymentsSimulated: boolean;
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
  onSignOut,
  paymentsSimulated,
  isLoading,
}: HeaderProps) {
  const [showProfileMenu, setShowProfileMenu] = useState(false);

  const tabTitles: Record<NavTab, { title: string; subtitle: string; icon: string }> = {
    overview: {
      title: "Overview",
      subtitle: "What is spent, set aside and left, in total and per envelope",
      icon: "dashboard",
    },
    procurement: {
      title: "Agent Procurement",
      subtitle: "Ask for a purchase, see why it was allowed or not, approve and pay",
      icon: "smart_toy",
    },
    agent_keys: {
      title: "Agent API Keys",
      subtitle: "Provision scoped tokens for LangChain, AutoGen, Cursor, and Claude Desktop MCP",
      icon: "key",
    },
    policy: {
      title: "Policy & Envelopes",
      subtitle: "Configure autonomous spending guardrails, recurring envelopes, and surge protection",
      icon: "policy",
    },
    audit: {
      title: "Audit Trail",
      subtitle: "Every decision and payment, in a signed chain that shows any tampering",
      icon: "receipt_long",
    },
  };

  const currentTab = tabTitles[activeTab] || tabTitles.overview;

  const totalInr = (budgetState?.total_limit_paise ?? activePolicy?.total_limit_paise ?? 0) / 100;
  const availableInr = (budgetState?.available_budget_paise ?? 0) / 100;

  const displayName = userProfile?.display_name ?? "";
  const userEmail = userProfile?.email ?? "";
  const initials = displayName
    .split(" ")
    .map((n) => n[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

  return (
    <header className="sticky top-0 z-30 flex items-center justify-between gap-4 h-16 px-6 bg-[#070B14]/85 backdrop-blur-xl border-b border-slate-800/80">
      {/* Left: Tab Title and Subtitle */}
      <div className="flex items-center gap-3 min-w-0">
        <div className="shrink-0 flex items-center justify-center w-9 h-9 rounded-xl bg-cyan-500/10 text-cyan-400 border border-cyan-500/20">
          <span className="material-symbols-outlined text-xl">{currentTab.icon}</span>
        </div>
        <div className="min-w-0">
          <h2 className="text-base font-bold text-slate-100 tracking-tight truncate">
            {currentTab.title}
          </h2>
          <p className="text-[11px] text-slate-400 truncate hidden xl:block">
            {currentTab.subtitle}
          </p>
        </div>
      </div>

      {/* Right: Wallet Balance Pill, Guide, Refresh, User Profile */}
      <div className="flex items-center gap-3 shrink-0 whitespace-nowrap">
        {/* Wallet Balance Pill */}
        <div className="flex items-center gap-3 px-3.5 py-1.5 rounded-xl bg-[#0C2340]/90 border border-cyan-500/20 shadow-glow text-xs">
          <div className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-cyan-400 shadow-[0_0_6px_#4cd7f6] animate-pulse" />
            <span className="text-slate-400 font-mono text-[11px]">Available</span>
            <span className="font-mono font-bold text-cyan-300">
              ₹{availableInr.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
            </span>
          </div>
          <span className="hidden xl:inline text-slate-400 text-[11px]">of</span>
          <div className="hidden xl:block text-slate-400 font-mono text-[11px]">
            ₹{totalInr.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
          </div>
        </div>

        {/* Integration Guide Button */}
        <button
          onClick={onOpenGuide}
          className="hidden 2xl:flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-cyan-500/10 hover:bg-cyan-500/20 text-cyan-300 border border-cyan-500/30 text-xs font-semibold transition-all shadow-[0_0_10px_rgba(6,182,212,0.15)]"
          title="Open Agent & Razorpay Walkthrough Guide"
        >
          <span className="material-symbols-outlined text-sm">menu_book</span>
          <span>Quickstart Guide</span>
        </button>

        {/* No real money moves in either mode */}
        <div
          className="hidden lg:flex items-center px-2.5 py-1.5 rounded-lg bg-amber-500/10 text-amber-300 border border-amber-500/30 text-[11px] font-semibold"
          title={
            paymentsSimulated
              ? "No Razorpay keys are set, so payments are simulated"
              : "Payments go through Razorpay's test mode"
          }
        >
          {paymentsSimulated ? "Payments simulated" : "Razorpay test mode"}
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
                {initials}
              </div>
            </div>
            <div className="hidden 2xl:flex flex-col text-left">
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

                <button
                  onClick={onSignOut}
                  className="w-full px-3 py-2 rounded-xl text-left text-xs text-slate-300 hover:bg-slate-800 flex items-center gap-2 transition-colors"
                >
                  <span className="material-symbols-outlined text-sm text-slate-400">logout</span>
                  <span>Sign out</span>
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
