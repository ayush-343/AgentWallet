import assert from "node:assert/strict";
import { test } from "node:test";
import type { PolicyDecision, ProposalDetail, RuleTraceItem } from "../types";
import {
  categoryChoices,
  categoryCode,
  dateField,
  endOfDay,
  isSameDraft,
  parseRupees,
  previewPolicy,
  readDraft,
  STARTING_DRAFT,
  type EnvelopeDraft,
  type PolicyDraft,
  type PolicyInput,
} from "./policyPreview.ts";

const POLICY: PolicyInput = {
  name: "Test policy",
  purpose: "cloud compute and office supplies",
  currency: "INR",
  total_limit_paise: 2_000_000,
  daily_limit_paise: 1_000_000,
  per_transaction_limit_paise: 500_000,
  approval_threshold_paise: 200_000,
  allowed_categories: ["cloud_compute", "office_supplies"],
  blocked_categories: ["gambling"],
  allowed_merchant_ids: ["aws-cloud-india", "staples-corporate"],
  new_merchant_requires_approval: true,
  min_trust_score_auto_approve: 75,
  expires_at: null,
  envelopes: [],
};

const ENVELOPE = {
  category_code: "office_supplies",
  name: "Office",
  allocated_paise: 1_000_000,
  recurring_period: "MONTHLY",
  per_tx_limit_paise: 400_000,
  auto_approve_threshold_paise: 100_000,
  is_active: true,
};

const rule = (rule_name: string, passed = true, decision: PolicyDecision = "DENY"): RuleTraceItem => ({
  rule_name,
  passed,
  decision: passed ? "APPROVE" : decision,
  reason_code: passed ? null : "SOME_REASON",
  details: {},
});

function purchase(then: PolicyDecision, rules: RuleTraceItem[] = [], changes: Partial<ProposalDetail> = {}): ProposalDetail {
  return {
    id: "p1",
    amount_paise: 150_000,
    purpose_snapshot: "printer paper",
    item_snapshot: { name: "Paper", category: "office_supplies", merchant_id: "staples-corporate", merchant_name: "Staples" },
    evaluation: { decision: then, reason_codes: [], explanations: [], rule_trace: rules, risk_score: 0, trust_score: 100, created_at: "" },
    ...changes,
  } as ProposalDetail;
}

/** The new decision about one purchase. Without a change in the result it is the old one. */
function decide(policy: Partial<PolicyInput>, proposal: ProposalDetail): PolicyDecision {
  const { changes } = previewPolicy({ ...POLICY, ...policy }, [proposal]);
  return changes[0]?.now ?? proposal.evaluation!.decision;
}

test("an amount equal to a limit is inside it, one paisa more is not", () => {
  const paper = purchase("APPROVE");
  assert.equal(decide({ approval_threshold_paise: 150_000 }, paper), "APPROVE");
  assert.equal(decide({ approval_threshold_paise: 149_999 }, paper), "REQUIRE_APPROVAL");
  assert.equal(decide({ per_transaction_limit_paise: 150_000 }, paper), "APPROVE");
  assert.equal(decide({ per_transaction_limit_paise: 149_999 }, paper), "DENY");
});

test("the lower automatic limit of the policy and the envelope decides", () => {
  const envelopes = [ENVELOPE];
  assert.equal(decide({ envelopes }, purchase("APPROVE")), "REQUIRE_APPROVAL");
  const generous = [{ ...ENVELOPE, auto_approve_threshold_paise: 400_000 }];
  assert.equal(decide({ envelopes: generous, approval_threshold_paise: 100_000 }, purchase("APPROVE")), "REQUIRE_APPROVAL");
});

test("an envelope with an automatic limit of zero leaves it to the policy", () => {
  assert.equal(decide({ envelopes: [{ ...ENVELOPE, auto_approve_threshold_paise: 0 }] }, purchase("APPROVE")), "APPROVE");
});

test("the envelope's purchase limit denies even when the policy's would not", () => {
  const envelopes = [{ ...ENVELOPE, per_tx_limit_paise: 149_999 }];
  const { changes } = previewPolicy({ ...POLICY, envelopes }, [purchase("APPROVE")]);
  assert.equal(changes[0].now, "DENY");
  assert.deepEqual(changes[0].rules.map((r) => r.rule_name), ["category_envelope_per_tx_limit"]);
});

test("an envelope counts only if it is on and for the same category", () => {
  const strict = { ...ENVELOPE, per_tx_limit_paise: 1 };
  assert.equal(decide({ envelopes: [{ ...strict, is_active: false }] }, purchase("APPROVE")), "APPROVE");
  assert.equal(decide({ envelopes: [{ ...strict, category_code: "hardware" }] }, purchase("APPROVE")), "APPROVE");
  assert.equal(decide({ envelopes: [{ ...strict, category_code: " Office_Supplies " }] }, purchase("APPROVE")), "DENY");
});

test("a blocked category is denied, also when it is allowed too", () => {
  assert.equal(decide({ blocked_categories: ["office_supplies"] }, purchase("APPROVE")), "DENY");
});

test("a category outside the allowed list is denied, and an empty list allows every category", () => {
  assert.equal(decide({ allowed_categories: ["cloud_compute"] }, purchase("APPROVE")), "DENY");
  assert.equal(decide({ allowed_categories: [], purpose: "" }, purchase("APPROVE")), "APPROVE");
});

test("without allowed categories the purchase has to fit the policy's purpose", () => {
  assert.equal(decide({ allowed_categories: [] }, purchase("APPROVE")), "APPROVE");
  assert.equal(decide({ allowed_categories: [], purpose: "travel" }, purchase("APPROVE")), "DENY");
});

test("allowing a category also settles the purpose rule that failed with it", () => {
  const denied = purchase("DENY", [rule("category_allowed", false), rule("purpose_match", false)]);
  assert.equal(decide({}, denied), "APPROVE");
});

test("a seller outside the list is denied, and an empty list allows every seller", () => {
  assert.equal(decide({ allowed_merchant_ids: ["aws-cloud-india"] }, purchase("APPROVE")), "DENY");
  assert.equal(decide({ allowed_merchant_ids: [] }, purchase("APPROVE")), "APPROVE");
  assert.equal(decide({ allowed_merchant_ids: [" Staples-Corporate"] }, purchase("APPROVE")), "APPROVE");
});

test("rules that depend on that moment keep their result", () => {
  const huge = { total_limit_paise: 99_000_000, daily_limit_paise: 99_000_000, min_trust_score_auto_approve: 0 };
  assert.equal(decide(huge, purchase("DENY", [rule("daily_limit", false)])), "DENY");
  assert.equal(decide(huge, purchase("DENY", [rule("available_budget", false)])), "DENY");
  for (const name of ["trust_score_check", "price_surge_protection", "new_merchant_check"]) {
    assert.equal(decide(huge, purchase("REQUIRE_APPROVAL", [rule(name, false, "REQUIRE_APPROVAL")])), "REQUIRE_APPROVAL");
  }
});

test("an envelope's balance no longer matters once the envelope is gone", () => {
  const denied = purchase("DENY", [rule("category_envelope_budget", false)]);
  assert.equal(decide({ envelopes: [{ ...ENVELOPE, auto_approve_threshold_paise: 0 }] }, denied), "DENY");
  assert.equal(decide({ envelopes: [] }, denied), "APPROVE");
});

test("a looser policy names the rule that no longer stops the purchase, with its new numbers", () => {
  const waiting = purchase("REQUIRE_APPROVAL", [rule("auto_approval_threshold", false, "REQUIRE_APPROVAL")]);
  const { changes } = previewPolicy(POLICY, [waiting]);
  assert.equal(changes[0].then, "REQUIRE_APPROVAL");
  assert.equal(changes[0].now, "APPROVE");
  assert.deepEqual(changes[0].rules.map((r) => [r.rule_name, r.passed, r.details?.threshold_paise]), [
    ["auto_approval_threshold", true, 200_000],
  ]);
});

test("a purchase that is denied for another reason now is not a change", () => {
  const denied = purchase("DENY", [rule("category_not_blocked", false)]);
  const result = previewPolicy({ ...POLICY, per_transaction_limit_paise: 1 }, [denied]);
  assert.deepEqual(result, { checked: 1, changes: [] });
});

test("only the last ten decided purchases are checked", () => {
  const undecided = purchase("APPROVE", [], { evaluation: null });
  const many = [undecided, ...Array.from({ length: 12 }, () => purchase("APPROVE"))];
  assert.equal(previewPolicy(POLICY, many).checked, 10);
  assert.equal(previewPolicy(POLICY, [undecided]).checked, 0);
});

test("amounts are read in rupees, with or without separators and paise", () => {
  assert.equal(parseRupees("2,000"), 200_000);
  assert.equal(parseRupees(" ₹1,00,000 "), 10_000_000);
  assert.equal(parseRupees("1500.5"), 150_050);
  assert.equal(parseRupees("0.29"), 29);
  assert.equal(parseRupees("0"), 0);
  for (const wrong of ["", "-5", "1.234", "ten", "1e5", "9".repeat(20)]) assert.equal(parseRupees(wrong), null);
});

const envelope = (changes: Partial<EnvelopeDraft> = {}): EnvelopeDraft => ({
  category: "office_supplies", name: "Office", budget: "10,000", perPurchase: "4,000", automatic: "1,000",
  period: "MONTHLY", isActive: true, ...changes,
});

const draft = (changes: Partial<PolicyDraft> = {}): PolicyDraft => ({
  name: "Test policy", purpose: "office", currency: "INR",
  total: "20,000", daily: "10,000", perPurchase: "5,000", automatic: "2,000",
  allowed: ["office_supplies"], blocked: ["gambling"], sellers: ["staples-corporate"],
  newSellersNeedApproval: true, trust: "75", expiresAt: null, envelopes: [envelope()], ...changes,
});

const NOW = new Date("2026-12-26T10:00:00Z");
const problems = (changes: Partial<PolicyDraft>) => Object.keys(readDraft(draft(changes), NOW).errors);

test("a valid form becomes the policy that the API expects", () => {
  const { policy, errors } = readDraft(draft(), NOW);
  assert.deepEqual(errors, {});
  assert.equal(policy?.total_limit_paise, 2_000_000);
  assert.equal(policy?.approval_threshold_paise, 200_000);
  assert.equal(policy?.min_trust_score_auto_approve, 75);
  assert.deepEqual(policy?.envelopes, [ENVELOPE]);
});

test("limits have to be above zero and in order, and equal ones are fine", () => {
  assert.deepEqual(problems({ total: "0" }), ["total"]);
  assert.deepEqual(problems({ daily: "" }), ["daily"]);
  assert.deepEqual(problems({ automatic: "5,001" }), ["automatic"]);
  assert.deepEqual(problems({ perPurchase: "10,001" }), ["perPurchase"]);
  assert.deepEqual(problems({ total: "4,000" }), ["perPurchase"]);
  assert.deepEqual(problems({ total: "5,000", daily: "5,000", automatic: "5,000" }), []);
});

test("a form with a mistake gives no policy", () => {
  assert.equal(readDraft(draft({ total: "" }), NOW).policy, null);
});

test("a category is either allowed or blocked", () => {
  assert.deepEqual(problems({ blocked: ["office_supplies"] }), ["categories"]);
});

test("each envelope has its own checks, and a category has only one", () => {
  assert.deepEqual(problems({ envelopes: [envelope({ budget: "0" })] }), ["envelopes.0.budget"]);
  assert.deepEqual(problems({ envelopes: [envelope({ name: " " })] }), ["envelopes.0.name"]);
  assert.deepEqual(problems({ envelopes: [envelope({ automatic: "4,001" })] }), ["envelopes.0.automatic"]);
  assert.deepEqual(problems({ envelopes: [envelope({ automatic: "0" })] }), []);
  assert.deepEqual(problems({ envelopes: [envelope(), envelope()] }), ["envelopes.1.category"]);
});

test("the trust score is a whole number up to 100, and the policy cannot have ended", () => {
  assert.deepEqual(problems({ trust: "101" }), ["trust"]);
  assert.deepEqual(problems({ trust: "7.5" }), ["trust"]);
  assert.deepEqual(problems({ trust: "0" }), []);
  assert.deepEqual(problems({ expiresAt: "2026-12-25T10:00:00Z" }), ["endDate"]);
  assert.deepEqual(problems({ expiresAt: "2026-12-26T10:00:01Z" }), []);
});

test("an end date lasts until the end of that day", () => {
  assert.equal(dateField(endOfDay("2027-03-31")), "2027-03-31");
  assert.equal(new Date(endOfDay("2027-03-31")!).getHours(), 23);
  assert.equal(endOfDay(""), null);
  assert.equal(dateField(null), "");
});

test("ticking a box off and on again is not a change", () => {
  const one = draft({ allowed: ["a", "b"] });
  assert.ok(isSameDraft(one, draft({ allowed: ["b", "a"] })));
  assert.ok(!isSameDraft(one, draft({ allowed: ["a"] })));
});

test("the starting policy can be saved as it is", () => {
  assert.deepEqual(readDraft(STARTING_DRAFT, NOW).errors, {});
});

test("a new category gets a code, and the choices list each category once", () => {
  assert.equal(categoryCode("  Travel  Bookings "), "travel_bookings");
  const choices = categoryChoices(["hardware", "travel"], ["travel"]);
  assert.equal(choices.filter((code) => code === "hardware").length, 1);
  assert.equal(choices.at(-1), "travel");
});
