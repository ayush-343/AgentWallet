import assert from "node:assert/strict";
import { test } from "node:test";
import type { AgentStep } from "../types";
import { describeStep, totals } from "./steps.ts";

function step(changes: Partial<AgentStep>): AgentStep {
  return {
    position: 1,
    kind: "tool",
    name: "search_catalog",
    input: {},
    output: {},
    duration_ms: 5,
    input_tokens: null,
    output_tokens: null,
    ...changes,
  };
}

const ORDER = { what: "A4 paper", quantity: 3, price_limit_inr: null, limit_is_per_item: false, ask_first: false };

test("the order that the model read is spelled out", () => {
  const plain = describeStep(step({ kind: "model", name: "read_order", output: ORDER }));
  assert.deepEqual([plain.title, plain.detail], ["Read the request", "3 × A4 paper"]);

  const limited = { ...ORDER, price_limit_inr: 2000, limit_is_per_item: true, ask_first: true };
  assert.equal(
    describeStep(step({ kind: "model", name: "read_order", output: limited })).detail,
    "3 × A4 paper, at most ₹2,000 each, ask a person first"
  );
});

test("a search names what it found", () => {
  const items = [{ name: "HP Paper" }, { name: "A3 Paper" }, { name: "Pens" }];
  const found = describeStep(step({ input: { query: "paper" }, output: { items } }));
  assert.deepEqual([found.title, found.detail], ['Searched for "paper"', "HP Paper, A3 Paper and 1 more"]);

  const nothing = describeStep(step({ input: { query: "lamp" }, output: { items: [], hint: "x" } }));
  assert.equal(nothing.detail, "Nothing found");
});

test("a proposal shows the total and the decision", () => {
  const output = { item_name: "HP Paper", quantity: 3, total_inr: 2400, decision: "REQUIRE_APPROVAL" };
  const proposed = describeStep(step({ name: "propose_purchase", output }));
  assert.equal(proposed.title, "Proposed 3 × HP Paper");
  assert.equal(proposed.detail, "₹2,400: waits for a person");
  assert.equal(proposed.tone, "warning");

  const checked = describeStep(step({ name: "check_purchase", output: { ...output, decision: "DENY" } }));
  assert.equal(checked.title, "Tested 3 × HP Paper without buying it");
  assert.deepEqual([checked.detail, checked.tone], ["₹2,400: would be denied", "bad"]);
});

test("a refused call shows why, and is not mistaken for a purchase", () => {
  const refused = describeStep(
    step({ name: "propose_purchase", input: { item_id: "x" }, output: { error: "No search returned 'x'." } })
  );
  assert.deepEqual([refused.title, refused.detail], ["A tool call was refused", "No search returned 'x'."]);
  assert.equal(refused.tone, "bad");
});

test("the budget is summed up", () => {
  const output = { total_left_inr: 20000, today_left_inr: 9500, categories: {} };
  assert.equal(
    describeStep(step({ name: "check_budget", output })).detail,
    "₹20,000 left in total, ₹9,500 today"
  );
});

test("a decision names the tool, or gives the answer", () => {
  const calls = [{ tool: "propose_purchase", arguments: { item_id: "pens", reason: "They are pens." } }];
  const chose = describeStep(step({ kind: "model", name: "decide", output: { text: "", calls } }));
  assert.deepEqual([chose.title, chose.detail], ["Chose to propose a purchase", "They are pens."]);

  const answered = describeStep(step({ kind: "model", name: "decide", output: { text: "No lamps.", calls: [] } }));
  assert.deepEqual([answered.title, answered.detail], ["Answered", "No lamps."]);
});

test("a fallback is never quiet", () => {
  const fallback = describeStep(
    step({ kind: "fallback", name: "ollama", output: { reason: "Ollama is not running." } })
  );
  assert.equal(fallback.title, "The model could not finish, so keyword matching took over");
  assert.deepEqual([fallback.detail, fallback.tone], ["Ollama is not running.", "warning"]);
});

test("a step this page does not know still has a title", () => {
  assert.equal(describeStep(step({ name: "new_tool", output: {} })).title, "new_tool");
});

test("totals count model calls, tokens and time", () => {
  const steps = [
    step({ kind: "model", duration_ms: 3200, input_tokens: 328, output_tokens: 39 }),
    step({ duration_ms: 8 }),
    step({ kind: "model", duration_ms: 5800, input_tokens: 1105, output_tokens: 50 }),
  ];
  assert.deepEqual(totals(steps), { modelCalls: 2, tokens: 1522, seconds: 9 });
});
