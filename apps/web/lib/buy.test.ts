import assert from "node:assert/strict";
import { test } from "node:test";
import type { AgentRun, AgentStep, ProposalDetail } from "../types";
import { inPlaceOf, modelLabel, runSummary, stepTime } from "./buy.ts";

const MODEL_STEP: AgentStep = {
  position: 1,
  kind: "model",
  name: "read_order",
  input: {},
  output: {},
  duration_ms: 3200,
  input_tokens: 1200,
  output_tokens: 39,
};

function run(changes: Partial<AgentRun>): AgentRun {
  return {
    run_id: "r1",
    state: "COMPLETED",
    request: "Pens",
    provider: "ollama",
    model: "qwen3.5:4b",
    answer: null,
    suggestion: null,
    steps: [],
    proposal_id: null,
    created_at: "2026-01-01T00:00:00Z",
    ...changes,
  };
}

test("a model is named with the place it runs", () => {
  const option = { model: "qwen3.5:4b", is_default: true, ready: true, note: null };
  assert.equal(modelLabel({ ...option, provider: "ollama" }), "qwen3.5:4b, on this computer");
  assert.equal(modelLabel({ ...option, provider: "claude", model: "opus" }), "opus, Claude API");
  assert.equal(modelLabel({ ...option, provider: "deterministic", model: null }), "Keyword matching, no model");
});

test("a very short step does not claim an exact time", () => {
  assert.equal(stepTime(4), "under 0.1 s");
  assert.equal(stepTime(3240), "3.2 s");
});

test("the summary says who read the request, and counts only model work", () => {
  assert.equal(runSummary(run({ provider: "deterministic", model: null })), "Read by keyword matching");
  assert.equal(
    runSummary(run({ provider: "caller", model: null })),
    "The item was chosen directly, so no model was used"
  );
  assert.equal(
    runSummary(run({ steps: [MODEL_STEP] })),
    "Read by qwen3.5:4b. 1 model call, 1,239 tokens, 3.2 s"
  );
  assert.equal(
    runSummary(run({ steps: [MODEL_STEP, { ...MODEL_STEP, position: 2 }] })),
    "Read by qwen3.5:4b. 2 model calls, 2,478 tokens, 6.4 s"
  );
});

test("a suggestion that was taken says what it replaced", () => {
  const before = { state: "DENIED", quantity: 1, amount_paise: 2800000, item_snapshot: { name: "4K Monitor" } } as unknown as ProposalDetail;
  assert.equal(inPlaceOf(before), "You chose this in place of 4K Monitor, ₹28,000, which the policy denied.");
  assert.equal(
    inPlaceOf({ ...before, state: "REJECTED", quantity: 2 }),
    "You chose this in place of 2 × 4K Monitor, ₹28,000."
  );
});
