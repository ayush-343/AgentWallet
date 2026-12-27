import type { ProposalState } from "../types";

export type Tone = "neutral" | "good" | "waiting" | "bad" | "active";

const STATES: Record<ProposalState, [label: string, tone: Tone]> = {
  DRAFT: ["Draft", "neutral"],
  SUBMITTED: ["Submitted", "neutral"],
  APPROVED: ["Approved", "good"],
  PENDING_APPROVAL: ["Needs approval", "waiting"],
  DENIED: ["Denied", "bad"],
  CHECKOUT_CREATED: ["Payment started", "active"],
  PAYMENT_PENDING: ["Payment pending", "active"],
  PAID: ["Paid", "good"],
  PAYMENT_FAILED: ["Payment failed", "bad"],
  EXPIRED: ["Expired", "neutral"],
  REJECTED: ["Rejected", "bad"],
};

export const stateLabel = (state: ProposalState) => STATES[state][0];
export const stateTone = (state: ProposalState) => STATES[state][1];
