import assert from "node:assert/strict";
import { test } from "node:test";
import type { ProposalDetail } from "../types";
import { decidedByOwner, waitingFor, waitingPurchases, withUpdate } from "./approvals.ts";

const purchase = (id: string, changes: Partial<ProposalDetail> = {}) =>
  ({ id, state: "PENDING_APPROVAL", created_at: "2026-12-26T10:00:00Z", updated_at: "2026-12-26T10:00:00Z", ...changes }) as ProposalDetail;
const ids = (proposals: ProposalDetail[]) => proposals.map(({ id }) => id);

test("only purchases that wait are listed, oldest first", () => {
  const list = [
    purchase("new", { created_at: "2026-12-26T12:00:00Z" }),
    purchase("paid", { state: "PAID" }),
    purchase("old", { created_at: "2026-12-26T09:00:00Z" }),
  ];
  assert.deepEqual(ids(waitingPurchases(list)), ["old", "new"]);
});

test("the owner's decisions are listed, newest first", () => {
  const decided = (id: string, decided_at: string) =>
    purchase(id, { state: "APPROVED", approval: { decision: "APPROVED", reason: null, decided_at } });
  const list = [decided("first", "2026-12-26T10:00:00Z"), purchase("waiting"), decided("last", "2026-12-26T11:00:00Z")];
  assert.deepEqual(ids(decidedByOwner(list)), ["last", "first"]);
});

test("a decision counts before the list is loaded again, and never replaces newer data", () => {
  const list = [purchase("a"), purchase("b")];
  const approved = purchase("a", { state: "APPROVED", updated_at: "2026-12-26T10:01:00Z" });
  assert.deepEqual(withUpdate(list, approved).map((p) => p.state), ["APPROVED", "PENDING_APPROVAL"]);
  const paid = purchase("a", { state: "PAID", updated_at: "2026-12-26T10:02:00Z" });
  assert.equal(withUpdate([paid], approved)[0].state, "PAID");
  assert.equal(withUpdate(list, null), list);
});

test("waiting time is said in the largest whole unit", () => {
  const start = "2026-12-26T10:00:00Z";
  const after = (minutes: number) => waitingFor(start, Date.parse(start) + minutes * 60_000);
  assert.equal(after(0.5), "less than a minute");
  assert.equal(after(1), "1 minute");
  assert.equal(after(59), "59 minutes");
  assert.equal(after(60), "1 hour");
  assert.equal(after(60 * 23), "23 hours");
  assert.equal(after(60 * 49), "2 days");
  assert.equal(after(-3), "less than a minute");
});
