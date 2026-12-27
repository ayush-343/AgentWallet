import type { RuleTraceItem } from "../types";
import { categoryName } from "./keys.ts";

/** ₹1,500 for whole rupees, ₹1,500.50 otherwise. */
export function rupees(paise: number): string {
  const digits = paise % 100 === 0 ? 0 : 2;
  return `₹${(paise / 100).toLocaleString("en-IN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })}`;
}

type Details = Record<string, any>;
type Describe = (details: Details, passed: boolean) => string;

function price(d: Details): string {
  if (d.usual_price_paise == null) return `${rupees(d.amount_paise)}, no price history yet`;
  const percent = d.percent_above_usual;
  const change = percent === 0 ? "same" : `${Math.abs(percent)}% ${percent > 0 ? "above" : "below"}`;
  const warning = d.reported_by_agent ? ". The agent reported a surge." : "";
  return `${rupees(d.amount_paise)}, usually ${rupees(d.usual_price_paise)} (${change})${warning}`;
}

/** Each rule's title, the numbers it needs, and how to say them. */
const RULES: Record<string, [title: string, needs: string[], say: Describe]> = {
  valid_amount: ["Amount", ["amount_paise"], (d) => rupees(d.amount_paise)],
  policy_active: ["Policy status", ["status"], (d) => d.status.toLowerCase()],
  policy_not_expired: [
    "Policy end date",
    [],
    (d) => (d.expires_at ? `until ${new Date(d.expires_at).toLocaleDateString("en-IN")}` : "no end date"),
  ],
  currency_match: [
    "Currency",
    ["proposal_currency", "policy_currency"],
    (d) => `${d.proposal_currency}, policy uses ${d.policy_currency}`,
  ],
  agent_key_category_scope: [
    "Agent's categories",
    ["category", "allowed_by_agent_key"],
    (d) => `${categoryName(d.category)}, key allows ${d.allowed_by_agent_key.map(categoryName).join(", ")}`,
  ],
  agent_key_per_tx_cap: [
    "Agent's own limit",
    ["amount_paise", "per_tx_limit"],
    (d) => `${rupees(d.amount_paise)}, limit ${rupees(d.per_tx_limit)}`,
  ],
  category_not_blocked: [
    "Blocked categories",
    ["category"],
    (d, passed) => `${categoryName(d.category)}, ${passed ? "not blocked" : "blocked"}`,
  ],
  category_allowed: [
    "Allowed categories",
    ["category"],
    (d, passed) => `${categoryName(d.category)}, ${passed ? "allowed" : "not allowed"}`,
  ],
  purpose_match: ["Policy purpose", ["proposal_purpose"], (d) => d.proposal_purpose],
  merchant_allowed: [
    "Approved merchants",
    ["merchant_name"],
    (d) => (d.allowed?.length ? d.merchant_name : `${d.merchant_name}. This policy allows any merchant.`),
  ],
  category_envelope_per_tx_limit: [
    "Envelope purchase limit",
    ["amount_paise", "per_tx_limit"],
    (d) => `${rupees(d.amount_paise)}, limit ${rupees(d.per_tx_limit)}`,
  ],
  category_envelope_budget: [
    "Envelope balance",
    ["amount_paise", "envelope_remaining"],
    (d) => `${rupees(d.amount_paise)}, ${rupees(d.envelope_remaining)} left in ${d.envelope}`,
  ],
  per_transaction_limit: [
    "Policy purchase limit",
    ["amount_paise", "per_tx_limit"],
    (d) => `${rupees(d.amount_paise)}, limit ${rupees(d.per_tx_limit)}`,
  ],
  available_budget: [
    "Total budget",
    ["amount_paise", "available_budget"],
    (d) => `${rupees(d.amount_paise)}, ${rupees(d.available_budget)} left`,
  ],
  daily_limit: [
    "Daily limit",
    ["amount_paise", "daily_remaining"],
    (d) => `${rupees(d.amount_paise)}, ${rupees(d.daily_remaining)} left today`,
  ],
  auto_approval_threshold: [
    "Automatic approval limit",
    ["amount_paise", "threshold_paise"],
    (d) => `${rupees(d.amount_paise)}, automatic up to ${rupees(d.threshold_paise)}`,
  ],
  price_surge_protection: ["Usual price", ["amount_paise"], price],
  new_merchant_check: [
    "Merchant history",
    ["past_purchases"],
    (d) => `${d.past_purchases} paid ${d.past_purchases === 1 ? "purchase" : "purchases"} so far`,
  ],
  trust_score_check: [
    "Trust score",
    ["trust_score", "min_required"],
    (d) => `${d.trust_score}, needs ${d.min_required}`,
  ],
  explicit_user_review: [
    "Review before buying",
    [],
    (_, passed) => (passed ? "nobody asked for one" : "a review was requested"),
  ],
};

/** A rule from the policy engine in plain words, with the numbers it used. */
export function describeRule(rule: RuleTraceItem): { title: string; detail: string } {
  const details = rule.details ?? {};
  const [title, needs, say] = RULES[rule.rule_name] ?? [undefined, [], () => ""];
  if (!title) {
    const words = rule.rule_name.replaceAll("_", " ");
    return { title: words[0].toUpperCase() + words.slice(1), detail: "" };
  }
  // Decisions saved by older versions can lack a number. Show the title alone then.
  return { title, detail: needs.every((key) => details[key] != null) ? say(details, rule.passed) : "" };
}
