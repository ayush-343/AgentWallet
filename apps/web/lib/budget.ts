import type { CategoryEnvelope, Policy } from "../types";
import { rupees } from "./rules.ts";

export interface BudgetSplit {
  limit: number;
  paid: number;
  held: number;
  left: number;
  /** How far paid and held money go past the limit. A new policy can set a smaller one. */
  over: number;
}

export function splitBudget(limit: number, paid: number, held: number): BudgetSplit {
  const rest = limit - paid - held;
  return { limit, paid, held, left: Math.max(0, rest), over: Math.max(0, -rest) };
}

type Part = "paid" | "held" | "left";

/** The width of each part in percent. A part that is not zero gets at least `min`, taken from the largest part. */
export function barWidths(split: BudgetSplit, min = 1): Record<Part, number> {
  const whole = split.paid + split.held + split.left;
  const widths = { paid: 0, held: 0, left: 0 };
  if (whole <= 0) return widths;

  const parts: Part[] = ["paid", "held", "left"];
  const largest = parts.reduce((a, b) => (split[b] > split[a] ? b : a));
  let rest = 100;
  for (const part of parts) {
    if (part === largest || split[part] <= 0) continue;
    widths[part] = Math.max(min, (split[part] / whole) * 100);
    rest -= widths[part];
  }
  widths[largest] = rest;
  return widths;
}

export function describeSplit({ limit, paid, held, left, over }: BudgetSplit): string {
  const end = over > 0 ? `${rupees(over)} over the budget of ${rupees(limit)}` : `${rupees(left)} left of ${rupees(limit)}`;
  return `${rupees(paid)} paid, ${rupees(held)} held, ${end}`;
}

/** The limits that decide in the end. The policy checks its own limits as well as the envelope's. */
export function effectiveLimits(envelope: CategoryEnvelope, policy: Policy): { perPurchase: number; automatic: number } {
  const perPurchase = policy.per_transaction_limit_paise;
  const automatic = policy.approval_threshold_paise;
  if (!envelope.is_active) return { perPurchase, automatic };
  return {
    perPurchase: Math.min(perPurchase, envelope.per_tx_limit_paise),
    // Zero means that the envelope has no automatic limit of its own
    automatic: Math.min(automatic, envelope.auto_approve_threshold_paise || automatic),
  };
}

const RENEWALS: Record<string, string> = {
  DAILY: "Every day",
  WEEKLY: "Weekly, on Monday",
  MONTHLY: "Monthly, on the 1st",
};

export const renewal = (period: string) => RENEWALS[period] ?? "Never";
