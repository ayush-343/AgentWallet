"use client";

import { useEffect, useRef, useState } from "react";
import { rupees } from "../lib/rules";
import type { BudgetState, UserProfile } from "../types";
import { Icon, type IconName } from "./icons";

interface HeaderProps {
  title: string;
  budget: BudgetState | null;
  user: UserProfile | null;
  paymentsSimulated: boolean;
  isLoading: boolean;
  onOpenMenu: () => void;
  onRefresh: () => void;
  onNewSetup: () => void;
  /** Missing outside demo mode. */
  onResetDemo?: () => void;
  onSignOut: () => void;
}

function initials(name: string): string {
  return name.split(" ").map((word) => word[0]).slice(0, 2).join("").toUpperCase();
}

export function Header({ title, budget, user, paymentsSimulated, isLoading, onOpenMenu, onRefresh, onNewSetup, onResetDemo, onSignOut }: HeaderProps) {
  const [isOpen, setIsOpen] = useState(false);
  const accountRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!isOpen) return;
    const onPointer = (event: PointerEvent) => {
      if (!accountRef.current?.contains(event.target as Node)) setIsOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setIsOpen(false);
      buttonRef.current?.focus();
    };
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [isOpen]);

  const actions: [IconName, string, (() => void) | undefined][] = [
    ["refresh", "Refresh the data", onRefresh],
    ["plus", "Set up a new policy", onNewSetup],
    ["trash", "Reset the demo", onResetDemo],
    ["signout", "Sign out", onSignOut],
  ];

  const payments = paymentsSimulated ? "Payments simulated" : "Razorpay test mode";

  return (
    <header className="sticky top-0 z-20 h-16 bg-white border-b border-line flex items-center gap-2 sm:gap-3 px-4 sm:px-6">
      <button type="button" onClick={onOpenMenu} aria-label="Open the menu" className="lg:hidden -ml-2 size-11 grid place-items-center rounded hover:bg-hover">
        <Icon name="menu" />
      </button>
      <h1 className="mr-auto text-lg sm:text-xl font-semibold tracking-heading truncate">{title}</h1>
      <p
        className="hidden sm:flex items-center gap-2 text-mute whitespace-nowrap"
        title={paymentsSimulated ? "No Razorpay keys are set, so payments are simulated" : "Payments go through Razorpay's test mode"}
      >
        <Icon name="info" />
        {payments}
      </p>
      <div className="text-mute whitespace-nowrap">
        {budget && (
          <p className="sm:border-l border-line sm:pl-5 sm:ml-2">
            <strong className="font-semibold text-ink">{rupees(budget.available_budget_paise)} left</strong>
            <span className="hidden sm:inline"> of {rupees(budget.total_limit_paise)}</span>
          </p>
        )}
        <p className="sm:hidden text-right text-xs">{payments}</p>
      </div>
      <div ref={accountRef} className="relative ml-1">
        <button
          ref={buttonRef}
          type="button"
          onClick={() => setIsOpen(!isOpen)}
          aria-expanded={isOpen}
          aria-label="Account"
          className="size-10 rounded-full bg-line text-xs font-semibold grid place-items-center hover:brightness-95 transition"
        >
          {user ? initials(user.display_name) : <Icon name="person" />}
        </button>
        {isOpen && (
          <div className="arrive absolute right-0 top-12 w-64 rounded-lg border border-line bg-white shadow-dialog p-2">
            {user && (
              <p className="px-3 py-2 mb-1 border-b border-line break-words">
                <span className="block font-semibold">{user.display_name}</span>
                <span className="block text-sm text-mute">{user.email}</span>
              </p>
            )}
            <ul>
              {actions.map(([icon, label, action]) =>
                action ? (
                  <li key={label}>
                    <button
                      type="button"
                      disabled={label === "Refresh the data" && isLoading}
                      onClick={() => {
                        setIsOpen(false);
                        action();
                      }}
                      className="w-full flex items-center gap-3 h-10 px-3 rounded text-left text-body font-medium hover:bg-hover disabled:opacity-55"
                    >
                      <Icon name={icon} className="size-5 text-mute" />
                      {label}
                    </button>
                  </li>
                ) : null
              )}
            </ul>
          </div>
        )}
      </div>
    </header>
  );
}
