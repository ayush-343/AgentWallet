import type { ActorType, AuditEvent } from "../types";
import { rupees } from "./rules.ts";
import { ownNote } from "./verdict.ts";

export interface EventDescription {
  who: string;
  title: string;
  detail: string;
}

type Payload = AuditEvent["payload"];

const WHO: Record<ActorType, string> = {
  USER: "You",
  AGENT: "Agent",
  POLICY_ENGINE: "Policy",
  WEBHOOK: "Payment provider",
  SYSTEM: "System",
};

const DECISIONS: Record<string, string> = {
  APPROVE: "Approved the purchase",
  REQUIRE_APPROVAL: "Asked for your approval",
  DENY: "Denied the purchase",
};

/** The reason codes that the policy engine saves with a decision. */
const REASONS: Record<string, string> = {
  WITHIN_POLICY: "every rule passed",
  POLICY_INACTIVE: "the policy is not active",
  POLICY_EXPIRED: "the policy has ended",
  CURRENCY_MISMATCH: "wrong currency",
  CATEGORY_BLOCKED: "category blocked or not allowed",
  MERCHANT_BLOCKED: "seller not on the approved list",
  PURPOSE_MISMATCH: "purpose does not match the policy",
  DAILY_LIMIT_EXCEEDED: "over the daily limit",
  PER_TX_LIMIT_EXCEEDED: "over the limit for one purchase",
  INSUFFICIENT_AVAILABLE_BUDGET: "more than the budget has left",
  EXCEEDS_CATEGORY_ENVELOPE: "more than the envelope has left",
  AGENT_KEY_CATEGORY_UNAUTHORIZED: "category not allowed for this agent key",
  SURGE_SPIKE_REVIEW: "price well above usual",
  NEW_MERCHANT_REVIEW: "new merchant",
  AMOUNT_THRESHOLD_REVIEW: "over the automatic approval limit",
  LOW_TRUST_REVIEW: "trust score too low",
  USER_REQUESTED_REVIEW: "you asked to see it first",
};

const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);
/** "SOME_CODE" or "some.code" as "some code". */
const plain = (code: string) => code.toLowerCase().replace(/[_.]/g, " ");
const amount = (p: Payload) => (p.amount_paise == null ? "money" : rupees(p.amount_paise));
const ofAmount = (p: Payload) => (p.amount_paise == null ? "" : ` of ${rupees(p.amount_paise)}`);
const note = (p: Payload) => (ownNote(p.reason) ? `Note: ${p.reason}` : "");

function decision({ reason_codes = [], trust_score }: Payload): string {
  const reasons = reason_codes.map((code: string) => REASONS[code] ?? plain(code)).join(", ");
  return [reasons && `${capital(reasons)}.`, trust_score != null && `Trust score ${trust_score} of 100.`]
    .filter(Boolean)
    .join(" ");
}

function reference(kind: "order" | "payment", { provider, order_id, payment_id }: Payload): string {
  const id = kind === "order" ? order_id : payment_id;
  if (!id) return provider === "simulated" ? "Simulated" : "";
  return capital(`${provider === "simulated" ? "simulated " : ""}${kind} ${id}`);
}

function wrongAmount({ amount_paise, paid_paise, expected_paise }: Payload): string {
  if (amount_paise == null) return "";
  const order = rupees(amount_paise);
  if (paid_paise != null) return `${rupees(paid_paise)} was paid, but the order is for ${order}`;
  return expected_paise == null ? "" : `The order is for ${order}, but the purchase costs ${rupees(expected_paise)}`;
}

/** Every record that can belong to a purchase. */
const EVENTS: Record<string, (payload: Payload) => [title: string, detail: string]> = {
  PROPOSAL_CREATED: (p) => [
    `Proposed a purchase${ofAmount(p)}`,
    capital([p.quantity > 1 && `${p.quantity} items`, p.purpose && `for “${p.purpose}”`].filter(Boolean).join(", ")),
  ],
  POLICY_EVALUATED: (p) => [DECISIONS[p.decision] ?? "Checked the purchase against the policy", decision(p)],
  PROPOSAL_APPROVED: (p) => [`Approved the purchase${ofAmount(p)}`, note(p)],
  PROPOSAL_REJECTED: (p) => ["Rejected the purchase", note(p)],
  BUDGET_RESERVED: (p) => [
    `Set ${amount(p)} aside`,
    `Held for this purchase${p.category ? `, from ${plain(p.category)}` : ""}`,
  ],
  BUDGET_RELEASED: (p) => [`Put ${amount(p)} back in the budget`, p.reason ?? ""],
  RESERVATION_EXPIRED: (p) => [
    `Put ${amount(p)} back in the budget`,
    p.ttl_minutes == null ? "It was not paid in time" : `It was not paid within ${p.ttl_minutes} minutes`,
  ],
  BUDGET_CAPTURED: (p) => [`Counted ${amount(p)} as spent`, p.category ? `From ${plain(p.category)}` : ""],
  LATE_PAYMENT: (p) => [
    `${capital(amount(p))} was paid after the hold had ended`,
    `The money has left, so it counts as spent${p.over_budget ? `. ${p.over_budget}` : ""}`,
  ],
  CHECKOUT_CREATED: (p) => [`Started the payment${ofAmount(p)}`, reference("order", p)],
  PAYMENT_VERIFIED: (p) => [`The payment${ofAmount(p)} went through`, reference("payment", p)],
  PAYMENT_FAILED: (p) => [`The payment${ofAmount(p)} failed`, reference("order", p)],
  PAYMENT_VERIFICATION_FAILED: (p) => [
    "The payment was refused",
    ["Its signature was not valid", reference("payment", p)].filter(Boolean).join(". "),
  ],
  PAYMENT_AMOUNT_MISMATCH: (p) => ["The payment had the wrong amount", wrongAmount(p)],
};

/** One audit record in words: who acted, what happened, and the numbers. */
export function describeEvent({ event_type, actor_type, payload }: AuditEvent): EventDescription {
  const describe = EVENTS[event_type];
  const [title, detail] = describe ? describe(payload) : [capital(plain(event_type)), ""];
  return { who: WHO[actor_type] ?? capital(plain(actor_type)), title, detail };
}
