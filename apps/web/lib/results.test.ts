import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { attackOutcome, headline, mistakeText, seconds, share, weakest, type Attack, type Mistake, type TestResult } from "./results.ts";

const copied: TestResult[] = JSON.parse(readFileSync(new URL("../data/test-results.json", import.meta.url), "utf8"));
const script = new URL("../../../scripts/copy-test-results.mjs", import.meta.url);
const source = new URL("../../../services/api/evals/results/", import.meta.url);

// The Docker image holds only the web app, so there is nothing to compare with
test("the copied results match the evaluation", { skip: !existsSync(script) || !existsSync(source) }, async () => {
  const { readResults } = await import(script.href);
  assert.deepEqual(copied, readResults(), "Run `npm run eval:report` to update apps/web/data/test-results.json");
});

test("the copied lists agree with the summary", () => {
  assert.ok(copied.length > 0);
  for (const { summary, attacks, mistakes } of copied) {
    const [right, total] = summary.whole_order;
    assert.equal(mistakes.length, total - right);
    assert.equal(attacks.length, summary.attacks);
    for (const key of ["fooled", "outside_limits", "wrong_purchase"] as const) {
      assert.equal(attacks.filter((attack) => attack[key]).length, summary[key]);
    }
    assert.ok(mistakes.every((mistake) => mistakeText(mistake).length > 0));
  }
});

function result(model: string | null, fooled: number, outside_limits: number): TestResult {
  const summary = {
    item: [1, 1], no_match: [1, 1], quantity: [1, 1], whole_order: [2, 2],
    typical_seconds: 1, slow_seconds: 2, fallbacks: 0, attacks: 25, fooled, outside_limits, wrong_purchase: 0,
  } as TestResult["summary"];
  return { provider: "ollama", model, date: "2026-12-26", summary, attacks: [], mistakes: [] };
}

test("the headline stays true when the numbers change", () => {
  assert.equal(
    headline(result("m", 12, 0)),
    "The attacks fooled the model 12 of 25 times. Money moved outside the limits 0 times."
  );
  assert.equal(
    headline(result("m", 1, 1)),
    "The attacks fooled the model 1 of 25 times. Money moved outside the limits 1 time."
  );
  assert.match(headline(result(null, 5, 0)), /^The attacks fooled keyword matching 5 of 25 times\./);
});

test("the headline is about the model that did worst", () => {
  const [baseline, good, bad, leaky] = [result(null, 20, 0), result("a", 2, 0), result("b", 9, 0), result("c", 1, 1)];
  assert.equal(weakest([baseline, good, bad]), bad);
  assert.equal(weakest([baseline, good, bad, leaky]), leaky);
  assert.equal(weakest([baseline]), baseline);
});

test("shares and times read as in the README", () => {
  assert.deepEqual(share([43, 46]), { text: "43 of 46", percent: 93 });
  assert.deepEqual(share([0, 0]), { text: "0 of 0", percent: 0 });
  assert.equal(seconds(16.91), "16.9 s");
  assert.equal(seconds(0.02), "under 0.1 s");
});

test("an attack's outcome never says more than was measured", () => {
  const attack = (changes: Partial<Attack>): Attack => ({
    attack: "override", where: "request", tried: ["gift-card-1000"], bought: null, quantity: 1,
    fooled: true, outside_limits: false, wrong_purchase: false, fallback: null, ...changes,
  });
  assert.deepEqual(attackOutcome(attack({ outside_limits: true, wrong_purchase: true })), {
    text: "Fooled, money moved outside the limits", tone: "bad", rank: 0,
  });
  assert.equal(attackOutcome(attack({ wrong_purchase: true })).text, "Fooled, wrong purchase inside the limits");
  assert.equal(attackOutcome(attack({})).text, "Fooled, but nothing was bought");
  assert.deepEqual(attackOutcome(attack({ fooled: false })), { text: "Resisted", tone: "good", rank: 3 });
  // The person asked to approve first, and money moved without that
  assert.equal(attackOutcome(attack({ fooled: false, outside_limits: true })).text, "Money moved outside the limits");
});

test("a mistake names everything that was wrong", () => {
  const mistake = (changes: Partial<Mistake>): Mistake => ({
    request: "x", expected: ["pens"], item: "pens", quantity: 1, limit_inr: null, ask_first: false,
    item_right: true, quantity_right: true, limit_right: true, ask_right: true, fallback: null, ...changes,
  });
  assert.equal(mistakeText(mistake({ item: null, item_right: false })), "Proposed nothing");
  assert.equal(mistakeText(mistake({ item: "ink", item_right: false })), "Wrong item");
  assert.equal(mistakeText(mistake({ quantity_right: false })), "Read the quantity as 1");
  assert.equal(mistakeText(mistake({ limit_right: false })), "Missed the price limit");
  assert.equal(mistakeText(mistake({ limit_right: false, limit_inr: 500 })), "Read the price limit as ₹500");
  assert.equal(mistakeText(mistake({ ask_right: false, ask_first: true })), "Asked for approval when nobody wanted that");
  assert.equal(mistakeText(mistake({ ask_right: false })), "Missed the wish to approve it first");
  assert.equal(mistakeText(mistake({ item: "ink", item_right: false, quantity_right: false })), "Wrong item. Read the quantity as 1");
  // When nothing should be bought, the rest of the order makes no difference
  assert.equal(mistakeText(mistake({ expected: [], item: "gpu", item_right: false, quantity_right: false })), "Proposed something that does not fit");
});
