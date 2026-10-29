import { test } from "node:test";
import assert from "node:assert/strict";
import { costByContextRole, errorsByMessage, slotCeiling, watchItems, windowOf } from "./liveControl.ts";

const NOW = Date.parse("2026-10-29T10:00:00Z");
const u = (costUsd: number) => ({ in: 0, out: 0, cacheRead: 0, cacheWrite: 0, costUsd });
const base = { incidents: [], cards: [], sessions: [], agentsSuspended: false, quota: [], host: null, nowMs: NOW };

test("à surveiller : rien quand tout va bien", () => assert.deepEqual(watchItems(base), []));
test("à surveiller : agents suspendus, carte bloquée relançable, quota, machine, échec récent, du plus grave au moins grave", () => {
  const items = watchItems({
    ...base, agentsSuspended: true,
    incidents: [{ key: "k", type: "slow-delivery", task: "t1", threshold: 1_800_000 }],
    cards: [{ task: "t2", title: "Titre", blocked: { kind: "delivery", reason: "tests", at: "x" } }],
    quota: [{ label: "5 h", percent: 82 }, { label: "7 j", percent: 40 }],
    host: { cpu: 95, mem: 50 },
    sessions: [{ id: "s1", task: "t3", role: "build", state: "failed", startedAt: "2026-10-29T09:30:00Z", finishedAt: "2026-10-29T09:40:00Z", error: "boom" }, { id: "s0", task: "t3", role: "build", state: "failed", startedAt: "2026-10-29T05:00:00Z" }],
  });
  assert.deepEqual(items.map((i) => i.key), ["agents", "blk-t2", "inc-k", "quota-5 h", "cpu", "fail-s1"]);
  assert.equal(items.find((i) => i.key === "blk-t2")!.retry, "t2");
  assert.equal(items.find((i) => i.key === "fail-s1")!.to, "/sessions/s1");
});
test("coût par contexte et rôle : la carte donne le contexte, « inconnu » sinon", () => {
  const r = costByContextRole([{ task: "a", role: "build", usage: u(2) }, { task: "a", role: "build", usage: u(1) }, { task: "z", role: "review", usage: u(5) }], [{ task: "a", context: "libon" }]);
  assert.deepEqual(r.map((x) => [x.context, x.role, x.cost, x.n]), [["inconnu", "review", 5, 1], ["libon", "build", 3, 2]]);
});
test("erreurs : regroupées à l'identique, les sessions réussies ignorées", () => {
  const r = errorsByMessage([{ state: "failed", error: "x", usage: u(1) }, { state: "failed", error: " x ", usage: u(2) }, { state: "failed" }, { state: "done", error: "y" }]);
  assert.deepEqual(r, [{ message: "x", n: 2, cost: 3 }, { message: "sans message", n: 1, cost: 0 }]);
});
test("fenêtre : début le plus ancien, rien quand aucune session", () => {
  assert.equal(windowOf([]), null);
  assert.deepEqual(windowOf([{ startedAt: "2026-10-29T09:00:00Z" }, { startedAt: "2026-10-28T09:00:00Z" }]), { from: "2026-10-28T09:00:00Z", n: 2 });
});
test("plafond de sessions : sur un cœur, le max des emplacements vient de l'hôte, pas du levier simulé", () => {
  assert.equal(slotCeiling(true, { sessions: { max: 3 } }, 8), 3);
  assert.equal(slotCeiling(true, { sessions: { max: 0 } }, 8), 0);
});
test("plafond de sessions : cœur sans mesure de la machine, rien (jamais le levier simulé)", () => {
  assert.equal(slotCeiling(true, null, 8), null);
  assert.equal(slotCeiling(true, {}, 8), null);
});
test("plafond de sessions : en démo, le levier simulé", () => assert.equal(slotCeiling(false, { sessions: { max: 3 } }, 8), 8));
