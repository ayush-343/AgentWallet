import type { CategoryEnvelope, Policy, PolicyDecision, ProposalDetail, RuleTraceItem } from "../types";
import { categoryName, KEY_CATEGORIES } from "./keys.ts";

/** What the API needs to create a policy. */
export type PolicyInput = Omit<Policy, "id" | "user_id" | "version" | "status" | "rule_snapshot" | "created_at" | "updated_at" | "envelopes"> & {
  envelopes: CategoryEnvelope[];
};

/* ---- The form ---- */

export interface EnvelopeDraft {
  category: string;
  name: string;
  budget: string;
  perPurchase: string;
  automatic: string;
  period: string;
  isActive: boolean;
}

/** A policy while it is edited. Amounts stay as typed, in rupees. */
export interface PolicyDraft {
  name: string;
  purpose: string;
  currency: string;
  total: string;
  daily: string;
  perPurchase: string;
  automatic: string;
  allowed: string[];
  blocked: string[];
  sellers: string[];
  newSellersNeedApproval: boolean;
  trust: string;
  expiresAt: string | null;
  envelopes: EnvelopeDraft[];
}

const MAX_RUPEES = 9_999_999_999;

/** The amount in paise, or null if it is not an amount. */
export function parseRupees(text: string): number | null {
  const digits = text.replace(/[₹,\s]/g, "");
  if (!/^\d+(\.\d{1,2})?$/.test(digits) || Number(digits) > MAX_RUPEES) return null;
  return Math.round(Number(digits) * 100);
}

/** 1,500 or 1,500.50, as it stands in a field next to a ₹ sign. */
export function rupeeField(paise: number): string {
  const digits = paise % 100 === 0 ? 0 : 2;
  return (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

/** The day of a moment, in the form a date input needs. */
export function dateField(iso: string | null): string {
  if (!iso) return "";
  const date = new Date(iso);
  const pad = (value: number, length = 2) => String(value).padStart(length, "0");
  return `${pad(date.getFullYear(), 4)}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export function endOfDay(day: string): string | null {
  return day ? new Date(`${day}T23:59:59`).toISOString() : null;
}

export function draftOf(policy: Policy): PolicyDraft {
  return {
    name: policy.name,
    purpose: policy.purpose,
    currency: policy.currency,
    total: rupeeField(policy.total_limit_paise),
    daily: rupeeField(policy.daily_limit_paise),
    perPurchase: rupeeField(policy.per_transaction_limit_paise),
    automatic: rupeeField(policy.approval_threshold_paise),
    allowed: policy.allowed_categories,
    blocked: policy.blocked_categories,
    sellers: policy.allowed_merchant_ids,
    newSellersNeedApproval: policy.new_merchant_requires_approval,
    trust: String(policy.min_trust_score_auto_approve),
    expiresAt: policy.expires_at,
    envelopes: (policy.envelopes ?? []).map((envelope) => ({
      category: envelope.category_code,
      name: envelope.name,
      budget: rupeeField(envelope.allocated_paise),
      perPurchase: rupeeField(envelope.per_tx_limit_paise),
      automatic: rupeeField(envelope.auto_approve_threshold_paise),
      period: envelope.recurring_period,
      isActive: envelope.is_active,
    })),
  };
}

const envelopeDraft = (category: string, name: string, budget: string, perPurchase: string, automatic: string): EnvelopeDraft => ({
  category,
  name,
  budget,
  perPurchase,
  automatic,
  period: "MONTHLY",
  isActive: true,
});

export const newEnvelope = (category: string) =>
  envelopeDraft(category, categoryName(category), "2,000", "1,000", "500");

/** Where a first policy starts. Every part of it can be changed before it is saved. */
export const STARTING_DRAFT: PolicyDraft = {
  name: "Agent spending policy",
  purpose: "Autonomous cloud compute, AI inference, and workplace operations",
  currency: "INR",
  total: "20,000",
  daily: "10,000",
  perPurchase: "5,000",
  automatic: "2,000",
  allowed: ["cloud_compute", "saas_subscriptions", "office_supplies"],
  blocked: ["gambling", "crypto", "adult"],
  sellers: ["aws-cloud-india", "openai-platform", "anthropic-api", "staples-corporate", "steelcase-workplace", "apple-india"],
  newSellersNeedApproval: true,
  trust: "75",
  expiresAt: null,
  envelopes: [
    envelopeDraft("cloud_compute", "Cloud", "10,000", "5,000", "2,000"),
    envelopeDraft("saas_subscriptions", "Software and AI", "6,000", "3,000", "1,500"),
    envelopeDraft("office_supplies", "Office", "4,000", "2,000", "1,000"),
  ],
};

/** Categories to choose from: the usual ones, then every other one in `more`. */
export function categoryChoices(...more: string[][]): string[] {
  return [...new Set([...KEY_CATEGORIES, "gift_cards", "gambling", "crypto", ...more.flat()])];
}

/** "Travel bookings" as the code that the policy engine compares. */
export const categoryCode = (text: string) => text.trim().toLowerCase().replace(/\s+/g, "_");

export function isSameDraft(a: PolicyDraft, b: PolicyDraft): boolean {
  // The order of these lists means nothing, and ticking a box again moves it to the end.
  const sorted = (draft: PolicyDraft) =>
    JSON.stringify({
      ...draft,
      allowed: draft.allowed.toSorted(),
      blocked: draft.blocked.toSorted(),
      sellers: draft.sellers.toSorted(),
    });
  return sorted(a) === sorted(b);
}

/** Messages by field: "total", "categories", "envelopes.0.budget" and so on. */
export type DraftErrors = Record<string, string>;

/** The policy in the form, or what has to be corrected first. */
export function readDraft(draft: PolicyDraft, now = new Date()): { policy: PolicyInput | null; errors: DraftErrors } {
  const errors: DraftErrors = {};

  const amount = (field: string, text: string, canBeZero = false): number => {
    const paise = parseRupees(text);
    if (paise === null) errors[field] = "Enter an amount in rupees, such as 2,000.";
    else if (paise === 0 && !canBeZero) errors[field] = "Enter an amount above ₹0.";
    return paise ?? 0;
  };
  /** Compares two amounts, but only if both can be read. */
  const isAbove = (field: string, value: number, limitField: string, limit: number) =>
    !errors[field] && !errors[limitField] && value > limit;

  if (!draft.name.trim()) errors.name = "Enter a name for the policy.";

  const total = amount("total", draft.total);
  const daily = amount("daily", draft.daily);
  const perPurchase = amount("perPurchase", draft.perPurchase);
  const automatic = amount("automatic", draft.automatic);
  if (isAbove("automatic", automatic, "perPurchase", perPurchase)) {
    errors.automatic = "This can't be above the limit per purchase.";
  }
  if (isAbove("perPurchase", perPurchase, "daily", daily)) {
    errors.perPurchase = "This can't be above the limit per day.";
  } else if (isAbove("perPurchase", perPurchase, "total", total)) {
    errors.perPurchase = "This can't be above the total limit.";
  }

  const both = draft.allowed.filter((code) => draft.blocked.includes(code));
  if (both.length > 0) {
    errors.categories = `${both.map(categoryName).join(", ")}: choose either allowed or blocked.`;
  }

  if (!/^\d+$/.test(draft.trust.trim()) || Number(draft.trust) > 100) {
    errors.trust = "Enter a whole number from 0 to 100.";
  }
  if (draft.expiresAt && new Date(draft.expiresAt) < now) {
    errors.endDate = "This day has passed, so every purchase would be denied. Choose a later one or clear the date.";
  }

  const envelopes = draft.envelopes.map((envelope, index): CategoryEnvelope => {
    const field = (name: string) => `envelopes.${index}.${name}`;
    if (!envelope.name.trim()) errors[field("name")] = "Enter a name.";
    if (draft.envelopes.findIndex((other) => other.category === envelope.category) < index) {
      errors[field("category")] = `${categoryName(envelope.category)} already has an envelope.`;
    }
    const allocated = amount(field("budget"), envelope.budget);
    const limit = amount(field("perPurchase"), envelope.perPurchase);
    const threshold = amount(field("automatic"), envelope.automatic, true);
    if (isAbove(field("automatic"), threshold, field("perPurchase"), limit)) {
      errors[field("automatic")] = "This can't be above the envelope's limit per purchase.";
    }
    return {
      category_code: envelope.category,
      name: envelope.name.trim(),
      allocated_paise: allocated,
      recurring_period: envelope.period,
      per_tx_limit_paise: limit,
      auto_approve_threshold_paise: threshold,
      is_active: envelope.isActive,
    };
  });

  if (Object.keys(errors).length > 0) return { policy: null, errors };
  return {
    errors,
    policy: {
      name: draft.name.trim(),
      purpose: draft.purpose,
      currency: draft.currency,
      total_limit_paise: total,
      daily_limit_paise: daily,
      per_transaction_limit_paise: perPurchase,
      approval_threshold_paise: automatic,
      allowed_categories: draft.allowed,
      blocked_categories: draft.blocked,
      allowed_merchant_ids: draft.sellers,
      new_merchant_requires_approval: draft.newSellersNeedApproval,
      min_trust_score_auto_approve: Number(draft.trust),
      expires_at: draft.expiresAt,
      envelopes,
    },
  };
}

/* ---- What the policy would have decided ---- */

const PREVIEWED = 10;

export interface PreviewChange {
  proposal: ProposalDetail;
  then: PolicyDecision;
  now: PolicyDecision;
  /** The rules that make the difference, with the numbers of the new policy. */
  rules: RuleTraceItem[];
}

export interface PolicyPreview {
  checked: number;
  changes: PreviewChange[];
}

const clean = (text: string) => text.toLowerCase().trim();
const words = (text: string) => text.replaceAll("_", " ").split(/\s+/).filter(Boolean);

/** `_purpose_matches` in services/api/app/policy_engine/evaluator.py */
function fitsPurpose(policy: PolicyInput, purpose: string, category: string): boolean {
  if (!policy.purpose || policy.allowed_categories.map(clean).includes(category)) return true;
  const allowed = clean(policy.purpose);
  const wanted = clean(purpose);
  const known = words(allowed);
  return (
    words(`${wanted} ${category}`).some((word) => known.includes(word)) ||
    allowed.includes(wanted) ||
    wanted.includes(allowed) ||
    allowed.includes(category)
  );
}

/**
 * The rules of a past purchase under another policy. It repeats the rules in evaluator.py that need
 * nothing but the policy and the purchase. The others depended on that moment, so they keep their result.
 */
function recheck(policy: PolicyInput, proposal: ProposalDetail, recorded: RuleTraceItem[]): RuleTraceItem[] {
  const amount = proposal.amount_paise;
  const item = proposal.item_snapshot;
  const category = clean(item.category ?? "");
  const allowed = policy.allowed_categories.map(clean);
  const sellers = policy.allowed_merchant_ids.map(clean);
  const envelope = policy.envelopes.find((e) => e.is_active && clean(e.category_code) === category);

  const named = { category: category && categoryName(category) };

  const rules: RuleTraceItem[] = [];
  const check = (rule_name: string, passed: boolean, otherwise: PolicyDecision, details: RuleTraceItem["details"]) =>
    rules.push({ rule_name, passed, decision: passed ? "APPROVE" : otherwise, reason_code: null, details });

  check("category_not_blocked", !policy.blocked_categories.map(clean).includes(category), "DENY", named);
  check("category_allowed", allowed.length === 0 || allowed.includes(category), "DENY", named);
  check("purpose_match", fitsPurpose(policy, proposal.purpose_snapshot, category), "DENY", {
    proposal_purpose: proposal.purpose_snapshot,
  });
  check("merchant_allowed", sellers.length === 0 || sellers.includes(clean(item.merchant_id ?? "")), "DENY", {
    merchant_name: item.merchant_name,
    allowed: policy.allowed_merchant_ids,
  });
  if (envelope) {
    check("category_envelope_per_tx_limit", amount <= envelope.per_tx_limit_paise, "DENY", {
      amount_paise: amount,
      per_tx_limit: envelope.per_tx_limit_paise,
    });
  }
  check("per_transaction_limit", amount <= policy.per_transaction_limit_paise, "DENY", {
    amount_paise: amount,
    per_tx_limit: policy.per_transaction_limit_paise,
  });
  // Zero means that the envelope has no automatic limit of its own.
  const threshold = Math.min(
    policy.approval_threshold_paise,
    envelope?.auto_approve_threshold_paise || policy.approval_threshold_paise
  );
  check("auto_approval_threshold", amount <= threshold, "REQUIRE_APPROVAL", {
    amount_paise: amount,
    threshold_paise: threshold,
  });

  const checkedAgain = new Set([...rules.map((rule) => rule.rule_name), "category_envelope_per_tx_limit"]);
  if (!envelope) checkedAgain.add("category_envelope_budget");
  return [...rules, ...recorded.filter((rule) => !checkedAgain.has(rule.rule_name))];
}

const STRICTNESS: PolicyDecision[] = ["APPROVE", "REQUIRE_APPROVAL", "DENY"];

function decisionOf(rules: RuleTraceItem[]): PolicyDecision {
  const strictest = Math.max(0, ...rules.map((rule) => (rule.passed ? 0 : STRICTNESS.indexOf(rule.decision))));
  return STRICTNESS[strictest];
}

/** Which of the last purchases this policy would have decided differently. Newest first, as the API lists them. */
export function previewPolicy(policy: PolicyInput, proposals: ProposalDetail[]): PolicyPreview {
  const decided = proposals.filter((proposal) => proposal.evaluation).slice(0, PREVIEWED);
  const changes = decided.flatMap((proposal): PreviewChange[] => {
    const { decision: then, rule_trace: recorded } = proposal.evaluation!;
    const rules = recheck(policy, proposal, recorded);
    const now = decisionOf(rules);
    if (now === then) return [];

    const stops = (list: RuleTraceItem[], decision: PolicyDecision) =>
      list.filter((rule) => !rule.passed && rule.decision === decision);
    if (STRICTNESS.indexOf(now) > STRICTNESS.indexOf(then)) {
      return [{ proposal, then, now, rules: stops(rules, now) }];
    }
    const lifted = stops(recorded, then).map(
      (old) =>
        rules.find((rule) => rule.rule_name === old.rule_name) ??
        // The envelope is gone, and its rule with it.
        { ...old, passed: true, details: {} }
    );
    return [{ proposal, then, now, rules: lifted }];
  });
  return { checked: decided.length, changes };
}
