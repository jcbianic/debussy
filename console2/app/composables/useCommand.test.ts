// Le bus de commandes : envoi, refus dit en français, relecture, exclusivité, différé annulable.
import assert from "node:assert/strict";
import test from "node:test";
import { BUSY_RECEIPT, createCommand } from "./useCommand.ts";

const ok = { ok: true, rev: 1 } as never;
const refus = { ok: false, error: { code: "conflict", message: "Carte déjà fermée" } } as never;

function setup(receipt: unknown = ok) {
  const sent: unknown[] = [];
  const bus = createCommand({ send: async (c) => { sent.push(c); return receipt as never; }, explain: (e) => `${e.code} : ${e.message}` });
  return { bus, sent };
}

test("run envoie kind + payload, rend le reçu et relit ensuite", async () => {
  const { bus, sent } = setup();
  const order: string[] = [];
  const receipt = await bus.run("close", { task: "T-1" }, { refresh: () => { order.push(`refresh busy=${bus.state.busy.value.close}`); } });
  assert.deepEqual(sent, [{ task: "T-1", kind: "close" }]);
  assert.equal(receipt?.ok, true);
  assert.deepEqual(order, ["refresh busy=true"]);
  assert.equal(bus.state.busy.value.close, false);
  assert.equal(bus.state.error.value, "");
});

test("un refus est dit dans state.error et rendu tel quel ; la relecture a lieu quand même", async () => {
  const { bus } = setup(refus);
  let refreshed = false;
  const receipt = await bus.run("close", { task: "T-1" }, { refresh: () => { refreshed = true; } });
  assert.equal(receipt?.ok, false);
  assert.equal(bus.state.error.value, "conflict : Carte déjà fermée");
  assert.equal(refreshed, true);
});

test("une panne de l'envoi devient un reçu « unavailable », jamais une exception", async () => {
  const bus = createCommand({ send: async () => { throw new Error("réseau coupé"); } });
  const receipt = await bus.run("agents");
  assert.deepEqual(receipt, { ok: false, error: { code: "unavailable", message: "réseau coupé" } });
  assert.equal(bus.state.busy.value.agents, false);
});

test("exclusive : un second geste de même clé n'est pas envoyé", async () => {
  const { bus, sent } = setup();
  const first = bus.run("ship-merge", {}, { key: "r1", exclusive: true });
  assert.deepEqual(await bus.run("ship-merge", {}, { key: "r1", exclusive: true }), BUSY_RECEIPT);
  await first;
  assert.equal(sent.length, 1);
  assert.equal((await bus.run("ship-merge", {}, { key: "r1", exclusive: true }))?.ok, true);
});

test("différé : rien ne part avant le délai ; annulé, run rend undefined et rien n'est envoyé", async () => {
  const { bus, sent } = setup();
  let undo: () => void = () => {};
  let dismissed = 0;
  const cancelled = bus.run("close", { task: "T-1" }, { delay: 50, announce: (u) => { undo = u; return () => { dismissed++; }; } });
  assert.deepEqual(sent, []);
  undo();
  assert.equal(await cancelled, undefined);
  assert.deepEqual(sent, []);
  assert.equal(dismissed, 1);
  assert.equal(bus.state.busy.value.close, false);
  const done = await bus.run("close", { task: "T-1" }, { delay: 5, announce: () => () => { dismissed++; } });
  assert.equal(done?.ok, true);
  assert.equal(sent.length, 1);
  assert.equal(dismissed, 2);
});

test("optimistic : appliqué avant tout envoi, retiré après la relecture sur un succès", async () => {
  const order: string[] = [];
  const bus = createCommand({ send: async () => { order.push("send"); return ok; } });
  const p = bus.run("mail-send", {}, { optimistic: () => { order.push("apply"); return () => order.push("revert"); }, refresh: () => { order.push("refresh"); } });
  assert.equal(order[0], "apply", "appliqué de façon synchrone, avant l'envoi");
  assert.ok(!order.includes("revert"), "pas retiré tant que le cœur n'a pas répondu et que l'état n'est pas relu");
  await p;
  assert.deepEqual(order, ["apply", "send", "refresh", "revert"]);
});

test("optimistic : retiré dès le refus (avant la relecture), et le refus est dit", async () => {
  const order: string[] = [];
  const { bus } = setup(refus);
  await bus.run("mail-send", {}, { optimistic: () => () => order.push("revert"), refresh: () => { order.push("refresh"); } });
  assert.deepEqual(order, ["revert", "refresh"]);
  assert.equal(bus.state.error.value, "conflict : Carte déjà fermée");
});

test("optimistic : une panne de l'envoi retire la surcouche, une seule fois", async () => {
  let reverts = 0;
  const bus = createCommand({ send: async () => { throw new Error("réseau coupé"); } });
  const r = await bus.run("agents", {}, { optimistic: () => () => { reverts += 1; } });
  assert.equal(r?.ok, false);
  assert.equal(reverts, 1);
});

test("optimistic : un geste exclusif refusé n'applique rien", async () => {
  let applied = 0;
  const { bus } = setup();
  const first = bus.run("k", {}, { key: "k", exclusive: true });
  const second = await bus.run("k", {}, { key: "k", exclusive: true, optimistic: () => { applied += 1; return () => {}; } });
  assert.equal(second, BUSY_RECEIPT);
  assert.equal(applied, 0);
  await first;
});

test("optimistic : un différé annulé retire la surcouche, sans reçu", async () => {
  let reverted = false;
  const { bus, sent } = setup();
  const r = await bus.run("close", { task: "T" }, { delay: 5, announce: (undo) => { undo(); return () => {}; }, optimistic: () => () => { reverted = true; } });
  assert.equal(r, undefined);
  assert.equal(reverted, true);
  assert.deepEqual(sent, []);
});
