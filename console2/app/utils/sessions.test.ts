import { test } from "node:test";
import assert from "node:assert/strict";
import { liveRoleLabel, sessionMinutes, sinceMinutes } from "./sessions.ts";

const NOW = Date.parse("2026-10-28T10:00:00Z");
test("durée : celle du cœur quand terminée, le temps écoulé quand en cours, rien sinon", () => {
  assert.equal(sessionMinutes({ startedAt: "2026-10-28T09:00:00Z", state: "done", durationMs: 120_000 }, NOW), 2);
  assert.equal(sessionMinutes({ startedAt: "2026-10-28T09:30:00Z", state: "running" }, NOW), 30);
  assert.equal(sessionMinutes({ startedAt: "2026-10-28T10:05:00Z", state: "running" }, NOW), 0, "jamais négatif");
  assert.equal(sessionMinutes({ startedAt: "2026-10-28T09:30:00Z", state: "failed" }, NOW), undefined);
  assert.equal(sinceMinutes("2026-10-28T09:50:00Z", NOW), 10);
});

import { sessionStats } from "./sessions.ts";
test("stats : coût, échecs et répartition par rôle, sans rien inventer quand rien n'est terminé", () => {
  const u = (costUsd: number) => ({ in: 0, out: 0, cacheRead: 0, cacheWrite: 0, costUsd });
  const s = sessionStats([
    { role: "build", state: "done", usage: u(2) }, { role: "build", state: "failed", usage: u(1) },
    { role: "review", state: "done", usage: u(1) }, { role: "build", state: "running", usage: u(0.5) }, { role: "lecture", state: "done" },
  ]);
  assert.equal(s.n, 5); assert.equal(s.running, 1); assert.equal(s.done, 3); assert.equal(s.failed, 1);
  assert.equal(s.cost, 4.5); assert.equal(s.failCost, 1);
  assert.equal(s.failRate, 0.25); assert.equal(s.costPerOk, 1);
  assert.deepEqual(s.byRole.map((r) => [r.role, r.n, r.failed]), [["build", 3, 1], ["review", 1, 0], ["lecture", 1, 0]]);
  const none = sessionStats([{ role: "build", state: "running" }]);
  assert.equal(none.failRate, undefined); assert.equal(none.costPerOk, undefined);
});

test("liveRoleLabel names an orchestration session Orchestration and keeps the role label otherwise", () => {
  assert.equal(liveRoleLabel({ role: "autre", profile: "orchestration" }), "Orchestration");
  assert.equal(liveRoleLabel({ role: "build", profile: "improve" }), "Construction");
  assert.equal(liveRoleLabel({ role: "cadrage", profile: "cadrage" }), "Cadrage");
  assert.equal(liveRoleLabel({ role: "autre", profile: "x" }), "Session");
});
