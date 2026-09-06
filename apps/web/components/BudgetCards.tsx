"use client";

import React from "react";
import { BudgetState } from "../types";

interface BudgetCardsProps {
  budget: BudgetState | null;
  isLoading: boolean;
}

function formatINR(paise: number): string {
  const rupees = paise / 100;
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(rupees);
}

export const BudgetCards: React.FC<BudgetCardsProps> = ({
  budget,
  isLoading,
}) => {
  if (isLoading && !budget) {
    return (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[1, 2, 3, 4].map((i) => (
          <div
            key={i}
            className="h-28 animate-pulse rounded-2xl border border-slate-800 bg-slate-900/50 p-5"
          />
        ))}
      </div>
    );
  }

  const totalPaise = budget?.total_limit_paise || 500000;
  const availablePaise = budget?.available_budget_paise ?? totalPaise;
  const reservedPaise = budget?.total_reserved_paise || 0;
  const capturedPaise = budget?.total_captured_paise || 0;
  const dailyLimitPaise = budget?.daily_limit_paise || totalPaise;
  const dailySpentPaise = budget?.daily_spent_paise || 0;
  const dailyRemainingPaise = budget?.daily_remaining_paise ?? dailyLimitPaise;

  const availablePct = Math.max(
    0,
    Math.min(100, (availablePaise / totalPaise) * 100)
  );
  const dailyPct = Math.max(
    0,
    Math.min(100, (dailySpentPaise / dailyLimitPaise) * 100)
  );

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {/* Total Budget */}
        <div className="relative overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/70 p-5 backdrop-blur-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
              Total Policy Limit
            </span>
            <span className="rounded-md bg-slate-800 p-1.5 text-slate-400">
              <svg
                className="h-4 w-4"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10"
                />
              </svg>
            </span>
          </div>
          <div className="mt-3">
            <p className="text-2xl font-bold tracking-tight text-white">
              {formatINR(totalPaise)}
            </p>
            <p className="mt-1 text-xs text-slate-400">
              Deterministic ceiling set by active policy
            </p>
          </div>
        </div>

        {/* Available Budget */}
        <div className="relative overflow-hidden rounded-2xl border border-emerald-500/20 bg-gradient-to-b from-emerald-950/20 to-slate-900/80 p-5 backdrop-blur-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wider text-emerald-400">
              Available Spend
            </span>
            <span className="rounded-md bg-emerald-500/10 p-1.5 text-emerald-400">
              <svg
                className="h-4 w-4"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"
                />
              </svg>
            </span>
          </div>
          <div className="mt-3">
            <p className="text-2xl font-bold tracking-tight text-emerald-300">
              {formatINR(availablePaise)}
            </p>
            <div className="mt-2 flex items-center gap-2">
              <div className="h-1.5 flex-1 rounded-full bg-slate-800">
                <div
                  className="h-1.5 rounded-full bg-emerald-400 transition-all duration-500"
                  style={{ width: `${availablePct}%` }}
                />
              </div>
              <span className="text-xs font-semibold text-emerald-400">
                {availablePct.toFixed(0)}%
              </span>
            </div>
          </div>
        </div>

        {/* Reserved / Holds */}
        <div className="relative overflow-hidden rounded-2xl border border-amber-500/20 bg-gradient-to-b from-amber-950/20 to-slate-900/80 p-5 backdrop-blur-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wider text-amber-400">
              Reserved / Holds
            </span>
            <span className="rounded-md bg-amber-500/10 p-1.5 text-amber-400">
              <svg
                className="h-4 w-4"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"
                />
              </svg>
            </span>
          </div>
          <div className="mt-3">
            <p className="text-2xl font-bold tracking-tight text-amber-300">
              {formatINR(reservedPaise)}
            </p>
            <p className="mt-1 text-xs text-amber-400/80">
              Locked for approved proposals awaiting checkout
            </p>
          </div>
        </div>

        {/* Captured / Paid */}
        <div className="relative overflow-hidden rounded-2xl border border-blue-500/20 bg-gradient-to-b from-blue-950/20 to-slate-900/80 p-5 backdrop-blur-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wider text-blue-400">
              Paid / Captured
            </span>
            <span className="rounded-md bg-blue-500/10 p-1.5 text-blue-400">
              <svg
                className="h-4 w-4"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M5 13l4 4L19 7"
                />
              </svg>
            </span>
          </div>
          <div className="mt-3">
            <p className="text-2xl font-bold tracking-tight text-blue-300">
              {formatINR(capturedPaise)}
            </p>
            <p className="mt-1 text-xs text-blue-400/80">
              Verified Razorpay Test Mode settlements
            </p>
          </div>
        </div>
      </div>

      {/* Daily limit tracker */}
      <div className="flex flex-wrap items-center justify-between rounded-xl border border-slate-800/80 bg-slate-900/40 px-4 py-2.5 text-xs text-slate-300">
        <div className="flex items-center gap-2">
          <span className="font-semibold text-slate-400">
            Daily Spend Ceiling:
          </span>
          <span className="font-mono text-white">
            {formatINR(dailyLimitPaise)}
          </span>
        </div>
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2">
            <span className="text-slate-400">Today&apos;s Spend:</span>
            <span className="font-mono font-semibold text-amber-300">
              {formatINR(dailySpentPaise)}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-slate-400">Daily Remaining:</span>
            <span className="font-mono font-semibold text-emerald-400">
              {formatINR(dailyRemainingPaise)}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
};
