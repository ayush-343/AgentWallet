import assert from "node:assert/strict";
import { test } from "node:test";
import type { ProposalDetail, RuleTraceItem } from "../types";
import { keyRules, ownNote, verdict, whyChosen } from "./verdict.ts";

const rule = (rule_name: string, passed = true, decision: RuleTraceItem["decision"] = "APPROVE"): RuleTraceItem => ({
  rule_name,
  passed,
  decision,
  reason_code: null,
});

const proposal = (changes: Partial<ProposalDetail>) => ({ state: "PENDING_APPROVAL", ...changes }) as ProposalDetail;
const evaluation = (explanations: string[]) => ({ explanations }) as ProposalDetail["evaluation"];

test("a purchase that waits says why, without repeating the heading", () => {
  const { title, tone, reasons } = verdict(
    proposal({
      evaluation: evaluation([
        "Needs human approval: amount ₹3,900.00 exceeds the auto-approval threshold of ₹1,000.00.",
      ]),
    })
  );
  assert.equal(title, "Needs your approval");
  assert.equal(tone, "waiting");
  assert.deepEqual(reasons, ["Amount ₹3,900 exceeds the auto-approval threshold of ₹1,000."]);
});

test("paise that are not zero stay in a reason", () => {
  const { reasons } = verdict(proposal({ evaluation: evaluation(["Requested ₹10.50 of ₹1,00,000.00."]) }));
  assert.deepEqual(reasons, ["Requested ₹10.50 of ₹1,00,000."]);
});

test("an approval says who gave it", () => {
  assert.equal(verdict(proposal({ state: "APPROVED" })).title, "Approved automatically");
  const byPerson = proposal({ state: "APPROVED", approval: { decision: "APPROVED", reason: "ok", decided_at: "" } });
  assert.equal(verdict(byPerson).title, "Approved by you");
});

test("a simulated payment is never shown as a real one", () => {
  const payment = { order_id: "o", payment_id: "p", status: "captured", simulated: true };
  assert.equal(verdict(proposal({ state: "PAID", payment })).title, "Paid (simulated)");
  assert.equal(verdict(proposal({ state: "PAID", payment: { ...payment, simulated: false } })).title, "Paid");
});

test("a denial and a rejection name who refused", () => {
  assert.equal(verdict(proposal({ state: "DENIED" })).title, "Denied by the policy");
  assert.equal(verdict(proposal({ state: "REJECTED" })).title, "Rejected by you");
});

test("the rules that failed come first, then the ones with money in them", () => {
  const rules = [
    rule("currency_match"),
    rule("per_transaction_limit"),
    rule("auto_approval_threshold", false, "REQUIRE_APPROVAL"),
    rule("category_not_blocked", false, "DENY"),
    rule("price_surge_protection"),
  ];
  assert.deepEqual(
    keyRules(rules, 4).map((r) => r.rule_name),
    ["category_not_blocked", "auto_approval_threshold", "per_transaction_limit", "price_surge_protection"]
  );
});

test("every failed rule is shown, even when there are more than the limit", () => {
  const rules = ["a", "b", "c"].map((name) => rule(name, false, "DENY"));
  assert.equal(keyRules(rules, 2).length, 3);
});

const failed = (rule_name: string, decision: "DENY" | "REQUIRE_APPROVAL", details: Record<string, unknown>) =>
  ({ rule_name, passed: false, decision, reason_code: null, details }) as RuleTraceItem;
const evaluated = (
  decision: "APPROVE" | "DENY" | "REQUIRE_APPROVAL",
  rule_trace: RuleTraceItem[],
  explanations = ["From the API."]
) => ({ decision, rule_trace, explanations }) as ProposalDetail["evaluation"];

test("a reason uses the numbers of the rule that failed, in plain words", () => {
  const { reasons } = verdict(
    proposal({
      evaluation: evaluated("REQUIRE_APPROVAL", [
        failed("auto_approval_threshold", "REQUIRE_APPROVAL", { amount_paise: 390000, threshold_paise: 100000 }),
        rule("daily_limit"),
      ]),
    })
  );
  assert.deepEqual(reasons, ["₹3,900 is over the ₹1,000 automatic approval limit."]);
});

test("a denial does not mention rules that would only have asked for approval", () => {
  const { reasons } = verdict(
    proposal({
      state: "DENIED",
      evaluation: evaluated("DENY", [
        failed("per_transaction_limit", "DENY", { amount_paise: 2800000, per_tx_limit: 500000 }),
        failed("auto_approval_threshold", "REQUIRE_APPROVAL", { amount_paise: 2800000, threshold_paise: 100000 }),
      ]),
    })
  );
  assert.deepEqual(reasons, ["₹28,000 is over the ₹5,000 limit for one purchase."]);
});

test("an approved purchase says that every rule passed", () => {
  const { reasons } = verdict(
    proposal({ state: "APPROVED", evaluation: evaluated("APPROVE", [rule("daily_limit"), rule("a")]) })
  );
  assert.deepEqual(reasons, ["All 2 rules passed."]);
});

test("a rule without its own sentence keeps the reason from the API", () => {
  const { reasons } = verdict(proposal({ evaluation: evaluated("DENY", [failed("something_new", "DENY", {})]) }));
  assert.deepEqual(reasons, ["From the API."]);
});

const asked = evaluated("REQUIRE_APPROVAL", [
  failed("auto_approval_threshold", "REQUIRE_APPROVAL", { amount_paise: 490000, threshold_paise: 200000 }),
]);
const approval = { decision: "APPROVED" } as ProposalDetail["approval"];

test("once the owner has decided, the reason says why they were asked", () => {
  for (const state of ["APPROVED", "REJECTED"] as const) {
    assert.deepEqual(verdict(proposal({ state, approval, evaluation: asked })).reasons, [
      "You were asked because: ₹4,900 is over the ₹2,000 automatic approval limit.",
    ]);
  }
});

test("a payment says what happened to the money, not which limit applied before", () => {
  const reasons = (changes: Partial<ProposalDetail>) =>
    verdict(proposal({ amount_paise: 490000, approval, evaluation: asked, ...changes })).reasons;
  assert.deepEqual(reasons({ state: "CHECKOUT_CREATED" }), ["₹4,900 of the budget is set aside for it."]);
  assert.deepEqual(reasons({ state: "PAYMENT_FAILED" }), [
    "The money set aside for it is back in the budget. Trying again checks the budget first.",
  ]);
  assert.deepEqual(reasons({ state: "PAID", payment: { simulated: true } as ProposalDetail["payment"] }), [
    "₹4,900 is taken from the budget. No real money moved.",
  ]);
  assert.deepEqual(reasons({ state: "PAID", payment: { simulated: false } as ProposalDetail["payment"] }), [
    "₹4,900 is taken from the budget.",
  ]);
});

test("an item that was picked directly is not explained as the agent's choice", () => {
  assert.deepEqual(whyChosen("Chosen directly for: Paper for the office"), ["Chosen directly for", "Paper for the office"]);
  assert.deepEqual(whyChosen("It fits every printer."), ["Why the agent chose it", "It fits every printer."]);
});

test("only a note that somebody wrote is shown", () => {
  assert.equal(ownNote("Needed before Friday"), "Needed before Friday");
  for (const filler of ["Approved by user", "Rejected by user", "Approved in the dashboard", "Rejected in the dashboard", "", null]) {
    assert.equal(ownNote(filler), null);
  }
});

test("the rules about price, trust and sellers have plain sentences too", () => {
  const reason = (name: string, decision: "DENY" | "REQUIRE_APPROVAL", details: Record<string, unknown>) =>
    verdict(proposal({ evaluation: evaluated(decision, [failed(name, decision, details)]) })).reasons[0];
  assert.equal(
    reason("price_surge_protection", "REQUIRE_APPROVAL", { amount_paise: 180000, usual_price_paise: 125000, percent_above_usual: 44 }),
    "₹1,800 is 44% above the usual ₹1,250."
  );
  assert.equal(
    reason("price_surge_protection", "REQUIRE_APPROVAL", { amount_paise: 180000, usual_price_paise: null, percent_above_usual: null, reported_by_agent: true }),
    "The agent reported that the price has jumped."
  );
  assert.equal(
    reason("trust_score_check", "REQUIRE_APPROVAL", { trust_score: 70, min_required: 75 }),
    "The trust score is 70, and automatic approval needs 75."
  );
  assert.equal(
    reason("new_merchant_check", "REQUIRE_APPROVAL", { merchant_name: "Acme" }),
    "This would be the first purchase from Acme."
  );
  assert.equal(reason("explicit_user_review", "REQUIRE_APPROVAL", {}), "This purchase was sent to you for review.");
  assert.equal(reason("merchant_allowed", "DENY", { merchant_name: "Acme" }), "Acme is not one of the approved sellers.");
});
