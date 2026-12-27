import assert from "node:assert/strict";
import { test } from "node:test";
import type { CategoryEnvelope, Policy } from "../types";
import { barWidths, describeSplit, effectiveLimits, renewal, splitBudget } from "./budget.ts";

const sum = (widths: { paid: number; held: number; left: number }) => widths.paid + widths.held + widths.left;

test("what is left is the budget without paid and held money", () => {
  assert.deepEqual(splitBudget(20_000, 5_000, 3_000), {
    limit: 20_000, paid: 5_000, held: 3_000, left: 12_000, over: 0,
  });
});

test("an overspent budget has nothing left and says by how much it is over", () => {
  const split = splitBudget(1_000, 900, 300);
  assert.equal(split.left, 0);
  assert.equal(split.over, 200);
  assert.deepEqual(barWidths(split), { paid: 75, held: 25, left: 0 });
});

test("the bar shows the real shares", () => {
  assert.deepEqual(barWidths(splitBudget(20_000, 5_000, 3_000)), { paid: 25, held: 15, left: 60 });
});

test("an untouched budget is all left", () => {
  assert.deepEqual(barWidths(splitBudget(20_000, 0, 0)), { paid: 0, held: 0, left: 100 });
});

test("a budget of zero draws an empty bar", () => {
  assert.deepEqual(barWidths(splitBudget(0, 0, 0)), { paid: 0, held: 0, left: 0 });
});

test("a tiny amount stays visible and the bar still adds up to 100", () => {
  const widths = barWidths(splitBudget(1_000_000, 1, 1), 2);
  assert.deepEqual(widths, { paid: 2, held: 2, left: 96 });
  assert.equal(sum(widths), 100);
});

test("a tiny rest stays visible when nearly everything is spent", () => {
  assert.deepEqual(barWidths(splitBudget(1_000_000, 999_999, 0), 2), { paid: 98, held: 0, left: 2 });
});

test("the words for the bar carry every amount", () => {
  assert.equal(
    describeSplit(splitBudget(2_000_000, 50_000, 390_000)),
    "₹500 paid, ₹3,900 held, ₹15,600 left of ₹20,000"
  );
  assert.equal(
    describeSplit(splitBudget(100_000, 90_000, 30_000)),
    "₹900 paid, ₹300 held, ₹200 over the budget of ₹1,000"
  );
});

const policy = { per_transaction_limit_paise: 500, approval_threshold_paise: 200 } as Policy;
const envelope = (changes: Partial<CategoryEnvelope>) =>
  ({ per_tx_limit_paise: 400, auto_approve_threshold_paise: 100, is_active: true, ...changes }) as CategoryEnvelope;

test("the stricter of the envelope's and the policy's limits applies", () => {
  assert.deepEqual(effectiveLimits(envelope({}), policy), { perPurchase: 400, automatic: 100 });
  assert.deepEqual(
    effectiveLimits(envelope({ per_tx_limit_paise: 900, auto_approve_threshold_paise: 900 }), policy),
    { perPurchase: 500, automatic: 200 }
  );
});

test("an envelope without its own automatic limit uses the policy's", () => {
  assert.equal(effectiveLimits(envelope({ auto_approve_threshold_paise: 0 }), policy).automatic, 200);
});

test("the limits of an envelope that is switched off do not apply", () => {
  assert.deepEqual(effectiveLimits(envelope({ is_active: false }), policy), { perPurchase: 500, automatic: 200 });
});

test("a renewal period is said in words", () => {
  assert.equal(renewal("MONTHLY"), "Monthly, on the 1st");
  assert.equal(renewal("WEEKLY"), "Weekly, on Monday");
  assert.equal(renewal("DAILY"), "Every day");
  assert.equal(renewal("NONE"), "Never");
});
