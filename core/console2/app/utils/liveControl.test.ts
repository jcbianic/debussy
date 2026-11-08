import { test } from "node:test";
import assert from "node:assert/strict";
import { blockedHead, costByContextRole, errorsByMessage, slotCeiling, watchItems, windowOf } from "./liveControl.ts";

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
test("à surveiller : une carte retenue faute de place attend, elle n'est pas en échec", () => {
  const items = watchItems({
    ...base,
    cards: [
      { task: "t4", title: "Retenue", blocked: { kind: "framing", reason: "pool plein", at: "x", pool: { running: 2, max: 2 } } },
      { task: "t5", title: "Cassée", blocked: { kind: "framing", reason: "boom", at: "x" } },
    ],
  });
  const t4 = items.find((i) => i.key === "blk-t4")!, t5 = items.find((i) => i.key === "blk-t5")!;
  assert.equal(t4.title, "En attente d'une place");
  assert.equal(t4.sev, "moyen");
  assert.equal(t4.detail, "Retenue : pool plein : 2/2");
  assert.ok(!/échec/i.test(t4.title + t4.detail));
  assert.equal(t5.title, "Cadrage en échec");
  assert.equal(t5.sev, "haut");
  assert.equal(t5.detail, "Cassée : boom");
  assert.deepEqual(items.map((i) => i.key), ["blk-t5", "blk-t4"]);
});
test("blockedHead : en attente d'une place avec un pool, cadrage en échec sans, livraison arrêtée", () => {
  assert.deepEqual(blockedHead({ kind: "framing", reason: "pool plein", at: "x", pool: { running: 2, max: 2 } }), { waiting: true, label: "en attente d'une place", cause: "pool plein : 2/2" });
  assert.deepEqual(blockedHead({ kind: "framing", reason: "boom", at: "x" }), { waiting: false, label: "cadrage en échec", cause: "boom" });
  assert.deepEqual(blockedHead({ kind: "delivery", reason: "tests", at: "x" }), { waiting: false, label: "arrêtée", cause: "tests" });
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
