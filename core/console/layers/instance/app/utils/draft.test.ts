import { test } from "node:test";
import assert from "node:assert/strict";
import { draftForce, draftState } from "./draft.ts";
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
  const late = outcome({ state: "published", at: new Date(NOW - 8000 - 1).toISOString() });
  assert.equal(draftState(waiting({ outcome: late }), NOW), null);
  assert.equal(draftState(waiting({ subjects: ["b"], count: 1, outcome: late }), NOW), "pending");
});

test("414:C7 a publication that leaves an alert stays until its window is seen; one without fades after 8 s", () => {
  const at = new Date(NOW - 8000 - 1).toISOString();
  const alerted = (o: Record<string, unknown>) => waiting({ outcome: outcome({ state: "published", at, ...o }) });
  assert.equal(draftState(alerted({ invalid: ["boards/x.toml"] }), NOW), "published", "invalid files stay past 8 s");
  assert.equal(draftState(alerted({ restart: [{ field: "gateway.port" }] }), NOW), "published", "a restart alone stays too");
  assert.equal(draftState(alerted({ invalid: ["x"] }), NOW, at), null, "seen: gone");
  assert.equal(draftState(alerted({ invalid: ["x"] }), NOW, "2020-01-01T00:00:00Z"), "published", "another publication's seen does not count");
  assert.equal(draftState(alerted({}), NOW), null, "no alert: 8 s");
  assert.equal(draftState(waiting({ subjects: ["b"], count: 1, outcome: outcome({ state: "published", at, invalid: ["x"] }) }), NOW), "pending", "what waits comes first");
});

test("414:C1 414:C2 414:C3 each state has its force", () => {
  const alerted = waiting({ outcome: outcome({ state: "published", invalid: ["x"] }) });
  const clean = waiting({ outcome: outcome({ state: "published" }) });
  const f = (w: Waiting) => draftForce(draftState(w, NOW), w);
  assert.equal(draftForce(null, waiting()), null);
  assert.equal(f(waiting({ subjects: ["a"], count: 1 })), "act", "pending");
  assert.equal(f(waiting({ subjects: ["a"], count: 1, outcome: outcome({ state: "failed" }) })), "act", "failed");
  assert.equal(f(waiting({ subjects: ["a"], count: 1, outcome: outcome({ state: "conflict" }) })), "watch", "conflict");
  assert.equal(f(waiting({ outcome: outcome({ state: "align_refused" }) })), "watch", "align_refused");
  assert.equal(f(alerted), "watch", "published with an alert");
  assert.equal(f(clean), "wait", "published without");
  assert.equal(f(waiting({ subjects: ["a"], count: 1, asked: true })), "wait", "asked");
  assert.equal(f(waiting({ subjects: ["a"], count: 1, outcome: outcome({ state: "publishing" }) })), "wait", "publishing");
});
