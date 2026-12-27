import type { ProposalDetail, ProposalState, RuleTraceItem } from "../types";
import { categoryName } from "./keys.ts";
import { rupees } from "./rules.ts";
import type { Tone } from "./states";

export interface Verdict {
  title: string;
  tone: Tone;
  reasons: string[];
}

const VERDICTS: Record<ProposalState, [title: string, tone: Tone]> = {
  DRAFT: ["Not decided yet", "neutral"],
  SUBMITTED: ["Not decided yet", "neutral"],
  APPROVED: ["Approved automatically", "good"],
  PENDING_APPROVAL: ["Needs your approval", "waiting"],
  DENIED: ["Denied by the policy", "bad"],
  CHECKOUT_CREATED: ["Payment started", "active"],
  PAYMENT_PENDING: ["Payment pending", "active"],
  PAID: ["Paid", "good"],
  PAYMENT_FAILED: ["Payment failed", "bad"],
  EXPIRED: ["Expired before it was paid", "neutral"],
  REJECTED: ["Rejected by you", "bad"],
};

/** The heading already says that approval is needed, and whole rupees read better without ".00". */
function plain(reason: string): string {
  const text = reason.replace(/^Needs human approval: /, "").replace(/(₹[\d,]+)\.00\b/g, "$1");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

type Details = Record<string, any>;

const over = (kind: string, limit: string) => (d: Details) =>
  `${rupees(d.amount_paise)} is over the ${rupees(d[limit])} ${kind}.`;

/** Why a rule failed, as a person would say it. Rules not listed here keep the reason from the API. */
const WHY: Record<string, (details: Details) => string> = {
  auto_approval_threshold: over("automatic approval limit", "threshold_paise"),
  per_transaction_limit: over("limit for one purchase", "per_tx_limit"),
  category_envelope_per_tx_limit: over("limit for one purchase from this envelope", "per_tx_limit"),
  agent_key_per_tx_cap: over("limit of this agent's key", "per_tx_limit"),
  category_envelope_budget: (d) =>
    `${rupees(d.amount_paise)} is more than the ${rupees(d.envelope_remaining)} left in ${d.envelope}.`,
  available_budget: (d) => `${rupees(d.amount_paise)} is more than the ${rupees(d.available_budget)} left in the budget.`,
  daily_limit: (d) => `${rupees(d.amount_paise)} is more than the ${rupees(d.daily_remaining)} left for today.`,
  price_surge_protection: (d) =>
    d.reported_by_agent || d.usual_price_paise == null
      ? "The agent reported that the price has jumped."
      : `${rupees(d.amount_paise)} is ${d.percent_above_usual}% above the usual ${rupees(d.usual_price_paise)}.`,
  trust_score_check: (d) => `The trust score is ${d.trust_score}, and automatic approval needs ${d.min_required}.`,
  new_merchant_check: (d) => `This would be the first purchase from ${d.merchant_name}.`,
  explicit_user_review: () => "This purchase was sent to you for review.",
  merchant_allowed: (d) => `${d.merchant_name} is not one of the approved sellers.`,
  category_not_blocked: (d) => `The policy blocks this kind of purchase: ${categoryName(d.category)}.`,
  category_allowed: (d) => `The policy does not allow this kind of purchase: ${categoryName(d.category)}.`,
};

function reasonsFor(evaluation: ProposalDetail["evaluation"]): string[] {
  const { decision, rule_trace: rules = [], explanations = [] } = evaluation ?? {};
  if (decision === "APPROVE" && rules.length > 0 && rules.every((rule) => rule.passed)) {
    return [`All ${rules.length} rules passed.`];
  }
  const failed = rules.filter((rule) => !rule.passed && rule.decision === decision);
  if (failed.length === 0 || failed.some((rule) => !WHY[rule.rule_name])) return explanations.map(plain);
  return failed.map((rule) => WHY[rule.rule_name](rule.details ?? {}));
}

/** The line under the heading: about the money once a payment has begun, and about the rules before that. */
function linesFor({ state, amount_paise, approval, payment, evaluation }: ProposalDetail): string[] {
  const amount = rupees(amount_paise);
  switch (state) {
    case "CHECKOUT_CREATED":
    case "PAYMENT_PENDING":
      return [`${amount} of the budget is set aside for it.`];
    case "PAYMENT_FAILED":
      return ["The money set aside for it is back in the budget. Trying again checks the budget first."];
    case "PAID":
      return [`${amount} is taken from the budget.${payment?.simulated ? " No real money moved." : ""}`];
  }
  const reasons = reasonsFor(evaluation);
  return approval ? reasons.map((reason) => `You were asked because: ${reason}`) : reasons;
}

/** What was decided about a purchase, by whom, and why. */
export function verdict(proposal: ProposalDetail): Verdict {
  const { state, approval, payment } = proposal;
  let [title, tone] = VERDICTS[state];
  if (state === "APPROVED" && approval) title = "Approved by you";
  if (state === "PAID" && payment?.simulated) title = "Paid (simulated)";
  return { title, tone, reasons: linesFor(proposal) };
}

const DIRECT = "Chosen directly for";

/** Whoever picks an item without a model gets the request itself as the reason. */
export function whyChosen(rationale: string): [label: string, reason: string] {
  return rationale.startsWith(`${DIRECT}: `)
    ? [DIRECT, rationale.slice(DIRECT.length + 2)]
    : ["Why the agent chose it", rationale];
}

/** The note on an approval. Without one, the API and older versions of this app fill in a phrase of their own. */
export const ownNote = (reason: string | null | undefined): string | null =>
  !reason || /^(Approved|Rejected) (by user|in the dashboard)$/.test(reason) ? null : reason;

/** The passed rules a person asks about first. */
const TELLING = [
  "auto_approval_threshold",
  "per_transaction_limit",
  "category_envelope_budget",
  "available_budget",
  "price_surge_protection",
  "merchant_allowed",
];

function rank(rule: RuleTraceItem): number {
  if (!rule.passed) return rule.decision === "DENY" ? -2 : -1;
  const place = TELLING.indexOf(rule.rule_name);
  return place === -1 ? TELLING.length : place;
}

export const byImportance = (rules: RuleTraceItem[]) => [...rules].sort((a, b) => rank(a) - rank(b));

/** Every rule that failed, then enough of the others to reach `count`. */
export function keyRules(rules: RuleTraceItem[], count: number): RuleTraceItem[] {
  const failed = rules.filter((rule) => !rule.passed).length;
  return byImportance(rules).slice(0, Math.max(count, failed));
}
