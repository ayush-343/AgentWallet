import type { ProposalState } from "../types";

const GREEN = "bg-emerald-500/15 text-emerald-300 border-emerald-500/30";
const AMBER = "bg-amber-500/15 text-amber-300 border-amber-500/30";
const RED = "bg-rose-500/15 text-rose-300 border-rose-500/30";
const BLUE = "bg-cyan-500/15 text-cyan-300 border-cyan-500/30";

const STATES: Record<ProposalState, [label: string, style: string]> = {
  DRAFT: ["Draft", BLUE],
  SUBMITTED: ["Submitted", BLUE],
  APPROVED: ["Approved", GREEN],
  PENDING_APPROVAL: ["Waiting for you", AMBER],
  DENIED: ["Denied", RED],
  CHECKOUT_CREATED: ["Payment started", BLUE],
  PAYMENT_PENDING: ["Payment pending", BLUE],
  PAID: ["Paid", GREEN],
  PAYMENT_FAILED: ["Payment failed", RED],
  EXPIRED: ["Expired", RED],
  REJECTED: ["Rejected", RED],
};

export const stateLabel = (state: ProposalState) => STATES[state][0];
export const stateStyle = (state: ProposalState) => STATES[state][1];
