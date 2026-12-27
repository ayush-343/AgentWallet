import assert from "node:assert/strict";
import { test } from "node:test";
import type { AgentApiKey } from "../types";
import { byKeyState, categoryName, keyState, parseLimit, whenUsed } from "./keys.ts";

const now = new Date(2026, 11, 26, 15, 0);
const key = (changes: Partial<AgentApiKey>) =>
  ({ name: "Bot", is_active: true, expires_at: null, ...changes }) as AgentApiKey;

test("a key is active until it is revoked or its end date has passed", () => {
  assert.equal(keyState(key({}), now), "active");
  assert.equal(keyState(key({ expires_at: new Date(2026, 11, 27).toISOString() }), now), "active");
  assert.equal(keyState(key({ expires_at: new Date(2026, 11, 25).toISOString() }), now), "expired");
  assert.equal(keyState(key({ is_active: false, expires_at: new Date(2026, 11, 25).toISOString() }), now), "revoked");
});

test("keys that still work come first, and otherwise keep their order", () => {
  const keys = [
    key({ name: "a", is_active: false }),
    key({ name: "b" }),
    key({ name: "c", expires_at: new Date(2026, 0, 1).toISOString() }),
    key({ name: "d" }),
  ];
  assert.deepEqual(byKeyState(keys, now).map(({ name }) => name), ["b", "d", "c", "a"]);
});

test("a category has a plain name, also one this page does not know", () => {
  assert.equal(categoryName("saas_subscriptions"), "Software and AI services");
  assert.equal(categoryName("travel_and_hotels"), "Travel and hotels");
});

test("a limit in rupees becomes paise", () => {
  assert.deepEqual(parseLimit("2000"), { paise: 200000 });
  assert.deepEqual(parseLimit(" ₹1,00,000.50 "), { paise: 10000050 });
  assert.deepEqual(parseLimit("19.99"), { paise: 1999 });
});

test("an empty limit means no limit", () => {
  assert.deepEqual(parseLimit("  "), { paise: null });
});

test("a limit that is not a usable amount is refused with a reason", () => {
  for (const text of ["abc", "-5", "1e5", "10.999", "₹", "0", "0.50", "99999999999999"]) {
    assert.ok("error" in parseLimit(text), text);
  }
});

test("last use shows the time today and the date before that", () => {
  assert.equal(whenUsed(null, now), "Never");
  assert.match(whenUsed(new Date(2026, 11, 26, 14, 32).toISOString(), now), /^Today, 2:32/);
  assert.equal(whenUsed(new Date(2026, 11, 25, 14, 32).toISOString(), now), "25 Dec 2026");
});
