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
