import { test } from "node:test";
import assert from "node:assert/strict";
import { draftState, PUBLISHED_STAYS } from "./draft.ts";
import type { Waiting } from "./instance.ts";

const NOW = Date.parse("2026-12-04T12:00:00Z");
const outcome = (o: { state: string } & Record<string, unknown>) => ({ title: "", url: "", why: "", at: "2026-12-04T11:59:58Z", invalid: [], blockers: [], restart: [], following: "", ...o });
const waiting = (o: Record<string, unknown> = {}) => ({ armed: true, subjects: [], count: 0, asked: false, outcome: null, ...o }) as unknown as Waiting;

test("331:C11 the pill has one state, the most pressing the draft says", () => {
  assert.equal(draftState(null, NOW), null);
  assert.equal(draftState(waiting({ armed: false, subjects: ["a"], count: 1 }), NOW), null, "no draft: nothing to publish");
  assert.equal(draftState(waiting(), NOW), null);
  assert.equal(draftState(waiting({ subjects: ["a"], count: 1 }), NOW), "pending");
  assert.equal(draftState(waiting({ subjects: ["a"], count: 1, asked: true }), NOW), "asked");
  assert.equal(draftState(waiting({ subjects: ["a"], count: 1, asked: true, outcome: outcome({ state: "publishing" }) }), NOW), "publishing", "taken: in progress before asked");
});

test("331:C11 conflict and failure stay while something waits, then give way to what waits", () => {
  const w = (state: string, subjects: string[]) => waiting({ subjects, count: subjects.length, outcome: outcome({ state }) });
  assert.equal(draftState(w("conflict", ["a"]), NOW), "conflict");
  assert.equal(draftState(w("failed", ["a"]), NOW), "failed");
  assert.equal(draftState(w("conflict", []), NOW), null);
});

test("331:C11 merged but not aligned stays until an alignment rewrites it; published only for a moment", () => {
  assert.equal(draftState(waiting({ outcome: outcome({ state: "align_refused", blockers: ["agents/x.toml"] }) }), NOW), "align_refused");
  assert.equal(draftState(waiting({ outcome: outcome({ state: "published" }) }), NOW), "published");
  const late = outcome({ state: "published", at: new Date(NOW - PUBLISHED_STAYS - 1).toISOString() });
  assert.equal(draftState(waiting({ outcome: late }), NOW), null);
  assert.equal(draftState(waiting({ subjects: ["b"], count: 1, outcome: late }), NOW), "pending");
});
