import assert from "node:assert/strict";
import { test } from "node:test";
import type { AuditEvent } from "../types";
import { describeEvent } from "./audit.ts";

function event(changes: Partial<AuditEvent>): AuditEvent {
  return {
    id: "e1",
    sequence: 1,
    hash: "ab",
    aggregate_type: "PROPOSAL",
    aggregate_id: "p1",
    event_type: "PROPOSAL_CREATED",
    actor_type: "AGENT",
    actor_id: null,
    correlation_id: null,
    payload: {},
    created_at: "2026-12-26T10:00:00Z",
    ...changes,
  };
}

const words = (changes: Partial<AuditEvent>) => {
  const { who, title, detail } = describeEvent(event(changes));
  return [who, title, detail];
};

test("a proposal says what, how much and for which request", () => {
  const payload = { item_id: "toner-hp-black", quantity: 2, amount_paise: 780000, purpose: "The printer is out of ink" };
  assert.deepEqual(words({ payload }), [
    "Agent",
    "Proposed a purchase of ₹7,800",
    "2 items, for “The printer is out of ink”",
  ]);
});

test("each policy decision has its own words and reasons", () => {
  const decided = (decision: string, reason_codes: string[]) =>
    words({ event_type: "POLICY_EVALUATED", actor_type: "POLICY_ENGINE", payload: { decision, reason_codes, trust_score: 90 } });

  assert.deepEqual(decided("APPROVE", ["WITHIN_POLICY"]), [
    "Policy",
    "Approved the purchase",
    "Every rule passed. Trust score 90 of 100.",
  ]);
  assert.deepEqual(decided("REQUIRE_APPROVAL", ["AMOUNT_THRESHOLD_REVIEW", "NEW_MERCHANT_REVIEW"]), [
    "Policy",
    "Asked for your approval",
    "Over the automatic approval limit, new merchant. Trust score 90 of 100.",
  ]);
  assert.deepEqual(decided("DENY", ["SOMETHING_NEW"]).slice(1), [
    "Denied the purchase",
    "Something new. Trust score 90 of 100.",
  ]);
});

test("money held, given back and spent shows the amount", () => {
  const payload = { amount_paise: 24000, category: "office_supplies" };
  assert.deepEqual(words({ event_type: "BUDGET_RESERVED", actor_type: "USER", payload }), [
    "You",
    "Set ₹240 aside",
    "Held for this purchase, from office supplies",
  ]);
  assert.deepEqual(words({ event_type: "BUDGET_RELEASED", payload: { ...payload, reason: "Payment failed" } }).slice(1), [
    "Put ₹240 back in the budget",
    "Payment failed",
  ]);
  assert.deepEqual(words({ event_type: "BUDGET_CAPTURED", payload }).slice(1), ["Counted ₹240 as spent", "From office supplies"]);
  assert.deepEqual(
    words({ event_type: "RESERVATION_EXPIRED", actor_type: "SYSTEM", payload: { ...payload, ttl_minutes: 15 } }),
    ["System", "Put ₹240 back in the budget", "It was not paid within 15 minutes"]
  );
});

test("a decision by a person keeps the note", () => {
  assert.deepEqual(
    words({ event_type: "PROPOSAL_APPROVED", actor_type: "USER", payload: { amount_paise: 390000, reason: "Needed today" } }),
    ["You", "Approved the purchase of ₹3,900", "Note: Needed today"]
  );
  assert.deepEqual(words({ event_type: "PROPOSAL_REJECTED", actor_type: "USER", payload: { reason: "Too dear" } }), [
    "You",
    "Rejected the purchase",
    "Note: Too dear",
  ]);
});

test("payment records say what the provider reported, and when it was simulated", () => {
  const payload = { order_id: "order_1", amount_paise: 24000, provider: "simulated" };
  assert.deepEqual(words({ event_type: "CHECKOUT_CREATED", actor_type: "USER", payload }), [
    "You",
    "Started the payment of ₹240",
    "Simulated order order_1",
  ]);
  assert.deepEqual(words({ event_type: "PAYMENT_VERIFIED", actor_type: "USER", payload: { ...payload, payment_id: "pay_1" } }), [
    "You",
    "The payment of ₹240 went through",
    "Simulated payment pay_1",
  ]);
  const real = { ...payload, provider: "razorpay" };
  assert.deepEqual(words({ event_type: "PAYMENT_FAILED", actor_type: "WEBHOOK", payload: real }), [
    "Payment provider",
    "The payment of ₹240 failed",
    "Order order_1",
  ]);
  assert.deepEqual(words({ event_type: "PAYMENT_VERIFICATION_FAILED", actor_type: "USER", payload: { ...real, payment_id: "pay_1" } }).slice(1), [
    "The payment was refused",
    "Its signature was not valid. Payment pay_1",
  ]);
});

test("a payment of the wrong amount shows both amounts", () => {
  const payload = { amount_paise: 24000, provider: "razorpay" };
  assert.equal(
    words({ event_type: "PAYMENT_AMOUNT_MISMATCH", payload: { ...payload, paid_paise: 100 } })[2],
    "₹1 was paid, but the order is for ₹240"
  );
  assert.equal(
    words({ event_type: "PAYMENT_AMOUNT_MISMATCH", payload: { ...payload, expected_paise: 39000 } })[2],
    "The order is for ₹240, but the purchase costs ₹390"
  );
});

test("a late payment says that the money has left anyway", () => {
  const late = (over_budget: string | null) =>
    words({ event_type: "LATE_PAYMENT", actor_type: "WEBHOOK", payload: { amount_paise: 24000, hold_ended_as: "EXPIRED", over_budget } });
  assert.deepEqual(late(null), [
    "Payment provider",
    "₹240 was paid after the hold had ended",
    "The money has left, so it counts as spent",
  ]);
  assert.equal(late("Daily limit exceeded.")[2], "The money has left, so it counts as spent. Daily limit exceeded.");
});

test("records that this page does not know, or that lack a number, are still readable", () => {
  assert.deepEqual(words({ event_type: "REFUND_REQUESTED", actor_type: "SYSTEM" }), ["System", "Refund requested", ""]);
  assert.deepEqual(words({ event_type: "payment.captured", actor_type: "WEBHOOK" }).slice(1), ["Payment captured", ""]);
  assert.deepEqual(words({ event_type: "BUDGET_RESERVED" }).slice(1), ["Set money aside", "Held for this purchase"]);
  assert.deepEqual(words({ event_type: "PROPOSAL_CREATED" }).slice(1), ["Proposed a purchase", ""]);
  assert.deepEqual(words({ event_type: "POLICY_EVALUATED" }).slice(1), ["Checked the purchase against the policy", ""]);
});
