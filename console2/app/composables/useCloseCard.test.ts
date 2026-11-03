// Fermeture d'une carte : toast annulable, appel du cœur, état « closing », erreur du cœur.
import assert from "node:assert/strict";
import test from "node:test";
import { createCloseCard } from "./useCloseCard.ts";

const ok = { ok: true } as never;
const refus = { ok: false, error: { code: "conflict", message: "Carte déjà fermée" } } as never;

function setup(receipt: unknown = ok) {
  const closed: string[] = [];
  const announced: string[] = [];
  let dismissed = 0;
  let undo: () => void = () => {};
  const c = createCloseCard({
    close: async (t) => { closed.push(t); return receipt as never; },
    announce: (t, u) => { announced.push(t); undo = u; return () => { dismissed++; }; },
    explain: (e) => `${e.code} : ${e.message}`,
    delay: 5,
  });
  return { c, closed, announced, undo: () => undo(), dismissed: () => dismissed };
}

test("fermer annonce, attend le délai puis appelle le cœur", async () => {
  const { c, closed, announced } = setup();
  const p = c.closeCard("T-1");
  assert.deepEqual(announced, ["T-1"]);
  assert.deepEqual(closed, []);
  await p;
  assert.deepEqual(closed, ["T-1"]);
  assert.equal(c.error.value, "");
  assert.equal(c.closing.value, false);
});

test("annuler avant le délai n'envoie rien et rend le bouton", async () => {
  const { c, closed, undo, dismissed } = setup();
  const p = c.closeCard("T-1");
  assert.equal(c.closing.value, true);
  undo();
  await p;
  await new Promise((r) => setTimeout(r, 20));
  assert.deepEqual(closed, []);
  assert.equal(c.closing.value, false);
  assert.equal(dismissed(), 1);
});

test("un second appel pendant la fermeture est ignoré", async () => {
  const { c, closed, announced } = setup();
  const first = c.closeCard("T-1");
  await c.closeCard("T-1");
  await first;
  assert.equal(closed.length, 1);
  assert.equal(announced.length, 1);
});

test("un refus du cœur garde le message et rend le bouton", async () => {
  const { c } = setup(refus);
  await c.closeCard("T-1");
  assert.equal(c.error.value, "conflict : Carte déjà fermée");
  assert.equal(c.closing.value, false);
});

test("optimiste : la carte est tenue « fermée » dès le geste, levée à l'annulation", async () => {
  const held: string[] = [];
  const lifted: string[] = [];
  let undo: () => void = () => {};
  const c = createCloseCard({
    close: async () => ok,
    announce: (_t, u) => { undo = u; return () => {}; },
    hold: (t) => { held.push(t); return () => { lifted.push(t); }; },
    explain: (e) => e.message,
    delay: 5,
  });
  const p = c.closeCard("T-1");
  assert.deepEqual(held, ["T-1"], "tenue avant le moindre envoi");
  assert.deepEqual(lifted, []);
  undo();
  await p;
  assert.deepEqual(lifted, ["T-1"]);
});
