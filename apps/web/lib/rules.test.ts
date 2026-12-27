import assert from "node:assert/strict";
import { test } from "node:test";
import { describeRule } from "./rules.ts";

const rule = (rule_name: string, details: Record<string, unknown>, passed = true) => ({
  rule_name,
  passed,
  decision: "APPROVE" as const,
  reason_code: null,
  details,
});

test("a limit shows the amount against what is left", () => {
  assert.deepEqual(
    describeRule(
      rule("daily_limit", { amount_paise: 80000, daily_remaining: 920000, daily_limit: 1000000 })
    ),
    { title: "Daily limit", detail: "₹800, ₹9,200 left today" }
  );
});

test("a check's name reads right whether it passed or failed", () => {
  const surge = { amount_paise: 180000, usual_price_paise: 125000, percent_above_usual: 44 };
  assert.equal(describeRule(rule("price_surge_protection", surge, false)).title, "Usual price");
});

test("a surge shows how far above the usual price it is", () => {
  const surge = { amount_paise: 180000, usual_price_paise: 125000, percent_above_usual: 44 };
  assert.equal(
    describeRule(rule("price_surge_protection", surge, false)).detail,
    "₹1,800, usually ₹1,250 (44% above)"
  );
});

test("a price below usual reads naturally", () => {
  const cheap = { amount_paise: 90000, usual_price_paise: 100000, percent_above_usual: -10 };
  assert.equal(
    describeRule(rule("price_surge_protection", cheap)).detail,
    "₹900, usually ₹1,000 (10% below)"
  );
});

test("no price history is said, not hidden", () => {
  assert.equal(
    describeRule(rule("price_surge_protection", { amount_paise: 100, usual_price_paise: null }))
      .detail,
    "₹1, no price history yet"
  );
});

test("an agent's own surge warning is credited to the agent", () => {
  const warned = {
    amount_paise: 100000,
    usual_price_paise: 100000,
    percent_above_usual: 0,
    reported_by_agent: true,
  };
  assert.equal(
    describeRule(rule("price_surge_protection", warned, false)).detail,
    "₹1,000, usually ₹1,000 (same). The agent reported a surge."
  );
});

test("the trust rule lists what cost points", () => {
  const trust = {
    trust_score: 70,
    min_required: 75,
    factors: [
      { reason: "First purchase from this approved merchant", points: -10 },
      { reason: "Price is over 20% above usual", points: -20 },
    ],
  };
  assert.equal(describeRule(rule("trust_score_check", trust, false)).detail, "70, needs 75");
});

test("an empty allowlist says any merchant is allowed", () => {
  assert.equal(
    describeRule(rule("merchant_allowed", { merchant_name: "Staples", allowed: [] })).detail,
    "Staples. This policy allows any merchant."
  );
});

test("a rule this page does not know still shows something readable", () => {
  assert.deepEqual(describeRule(rule("brand_new_rule", { limit: 3 })), {
    title: "Brand new rule",
    detail: "",
  });
});

test("records from older versions, with missing numbers, do not break the page", () => {
  assert.equal(describeRule(rule("daily_limit", {})).detail, "");
  assert.equal(describeRule({ ...rule("daily_limit", {}), details: undefined }).detail, "");
});

test("a requested review is told apart from none", () => {
  assert.equal(describeRule(rule("explicit_user_review", {})).detail, "nobody asked for one");
  assert.equal(describeRule(rule("explicit_user_review", {}, false)).detail, "a review was requested");
});

test("an amount over a limit does not read as a part of it", () => {
  const detail = (name: string, details: Record<string, unknown>) =>
    describeRule(rule(name, { amount_paise: 2800000, ...details }, false)).detail;
  for (const name of ["per_transaction_limit", "category_envelope_per_tx_limit", "agent_key_per_tx_cap"]) {
    assert.equal(detail(name, { per_tx_limit: 500000 }), "₹28,000, limit ₹5,000");
  }
  assert.equal(detail("available_budget", { available_budget: 2000000 }), "₹28,000, ₹20,000 left");
  assert.equal(detail("category_envelope_budget", { envelope_remaining: 600000, envelope: "Cloud" }), "₹28,000, ₹6,000 left in Cloud");
});

test("categories are named, and say whether they are blocked or allowed", () => {
  const detail = (name: string, details: Record<string, unknown>, passed: boolean) => describeRule(rule(name, details, passed)).detail;
  assert.equal(detail("category_not_blocked", { category: "office_supplies" }, true), "Office supplies, not blocked");
  assert.equal(detail("category_not_blocked", { category: "gambling" }, false), "Gambling, blocked");
  assert.equal(detail("category_allowed", { category: "cloud_compute" }, true), "Cloud services, allowed");
  assert.equal(detail("category_allowed", { category: "gift_cards" }, false), "Gift cards, not allowed");
  assert.equal(
    detail("agent_key_category_scope", { category: "gift_cards", allowed_by_agent_key: ["cloud_compute", "hardware"] }, false),
    "Gift cards, key allows Cloud services, Hardware"
  );
});
