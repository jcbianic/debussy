import { test } from "node:test";
import assert from "node:assert/strict";
import type { CardView, Snapshot } from "../contract/contract.ts";
import { applyDelta, diffSnapshots, isDelta, reconcile, same } from "./delta.ts";

const card = (task: string, step = "building", extra: object = {}) => ({ context: "self", task, step, since: "2026-10-01T00:00:00.000Z", rev: `r-${task}-${step}`, framing: { version: 1, status: "validated", fields: { title: `t-${task}` } }, ...extra }) as unknown as CardView;
const snap = (rev: number, cards: CardView[], extra: object = {}) => ({ v: 1, rev, at: `t${rev}`, contexts: [{ id: "self", label: "Self" }], steps: [{ id: "building", label: "B" }], cards, versions: {}, incidents: [], capabilities: ["verdict"], unavailable: [], ...extra }) as unknown as Snapshot;
const json = (x: unknown) => JSON.parse(JSON.stringify(x));

test("delta : appliquer la différence redonne exactement le nouveau snapshot, et ne touche pas à l'ancien", () => {
  const cards = [card("a"), card("b"), card("c")];
  const prev = snap(1, cards);
  const next = snap(2, [card("a"), card("b", "review"), card("c")], { sessionsRunning: 1 });
  const frozen = JSON.stringify(prev);
  const delta = diffSnapshots(prev, next)!;
  assert.deepEqual(delta.cards, { put: [card("b", "review")] }, "une seule carte, pas d'ordre : la composition n'a pas changé");
  assert.deepEqual(delta.set, { at: "t2", sessionsRunning: 1 });
  const out = applyDelta(prev, delta)!;
  assert.deepEqual(json(out), json(next));
  assert.equal(JSON.stringify(prev), frozen);
  assert.equal(out.cards[0], prev.cards[0], "les cartes inchangées gardent leur identité");
  assert.equal(out.steps, prev.steps);
});

test("delta : carte ajoutée, retirée, déplacée : l'ordre complet est dit, et seulement alors", () => {
  const prev = snap(1, [card("a"), card("b"), card("c")]);
  for (const cards of [[card("n"), card("a"), card("b"), card("c")], [card("a"), card("c")], [card("c"), card("a"), card("b")], [card("a"), card("b"), card("c"), card("d")]]) {
    const next = snap(2, cards);
    const delta = diffSnapshots(prev, next)!;
    assert.ok(delta.cards?.order, "l'ordre est dit");
    assert.deepEqual(json(applyDelta(prev, delta)), json(next));
  }
  const unchanged = diffSnapshots(prev, snap(2, [card("a"), card("b"), card("c")]))!;
  assert.equal(unchanged.cards, undefined);
});

test("delta : une clé disparue est retirée, une clé ajoutée est posée", () => {
  const prev = snap(1, [card("a")], { agents: { state: "active" }, brand: { name: "M" } });
  const next = snap(2, [card("a")], { brand: { name: "M" }, quota: { account: { known: false } } });
  const delta = diffSnapshots(prev, next)!;
  assert.deepEqual(delta.unset, ["agents"]);
  assert.deepEqual(json(applyDelta(prev, delta)), json(next));
});

test("delta : une suite de différences rejoue la suite des snapshots (essai aléatoire)", () => {
  let seed = 11;
  const rnd = (n: number) => (seed = (seed * 1664525 + 1013904223) % 2 ** 32) % n;
  const steps = ["framing", "building", "review", "delivering", "delivered"];
  let cards = Array.from({ length: 30 }, (_, i) => card(`p-${i}`, steps[i % 5]));
  let truth = snap(1, cards);
  let client = json(truth) as Snapshot;
  let fulls = 0;
  for (let rev = 2; rev < 400; rev++) {
    cards = [...cards];
    for (let k = rnd(3); k >= 0; k--) {
      const op = rnd(5);
      if (op === 0) cards.splice(rnd(cards.length + 1), 0, card(`n-${rev}-${k}`, steps[rnd(5)]));
      else if (op === 1 && cards.length > 3) cards.splice(rnd(cards.length), 1);
      else if (op === 2 && cards.length > 3) cards.reverse();
      else { const i = rnd(cards.length); cards[i] = card(cards[i]!.task, steps[rnd(5)], { blocked: rnd(2) ? { kind: "delivery", reason: "x", at: "t" } : undefined }); }
    }
    const next = snap(rev, cards, rnd(4) === 0 ? { sessionsRunning: rnd(5) } : {});
    const delta = diffSnapshots(truth, next);
    if (delta) client = applyDelta(client, json(delta))!;
    else { fulls++; client = json(next); }
    assert.deepEqual(client, json(next), `révision ${rev}`);
    truth = next;
  }
  assert.ok(fulls < 100, `le snapshot entier reste l'exception (${fulls}/400)`);
});

test("delta : trop de cartes changées, tâches en double ou sans tâche : le snapshot entier (undefined)", () => {
  const prev = snap(1, [card("a"), card("b"), card("c"), card("d")]);
  assert.equal(diffSnapshots(prev, snap(2, [card("a", "x"), card("b", "x"), card("c", "x"), card("d")])), undefined);
  assert.equal(diffSnapshots(prev, snap(2, [card("a"), card("a"), card("c"), card("d")])), undefined);
  assert.equal(diffSnapshots(prev, snap(2, [{ ...card("a"), task: undefined } as unknown as CardView, card("b"), card("c"), card("d")])), undefined);
  assert.equal(diffSnapshots(prev, snap(1, prev.cards)), undefined, "une révision qui n'avance pas n'est pas une différence");
});

test("delta : appliquée à une autre base, ou avec une carte inconnue dans l'ordre, elle est refusée", () => {
  const prev = snap(5, [card("a"), card("b")]);
  assert.equal(applyDelta(prev, { base: 4, rev: 6 }), undefined);
  assert.equal(applyDelta(prev, { base: 5, rev: 6, cards: { put: [], order: ["a", "zzz"] } }), undefined);
});

test("reconcile : appliquer sur sa base, ignorer ce qu'on a déjà, relire s'il manque un maillon", () => {
  const cur = snap(5, [card("a")]);
  const ahead = { base: 5, rev: 6, set: { at: "x" } };
  assert.equal(reconcile(cur, ahead).action, "apply");
  assert.equal(reconcile(snap(6, [card("a")]), ahead).action, "ignore", "une relecture directe l'a devancé");
  assert.equal(reconcile(snap(9, [card("a")]), ahead).action, "ignore");
  assert.equal(reconcile(snap(3, [card("a")]), ahead).action, "resync", "il est avant la base : un maillon manque");
  assert.equal(reconcile(null, ahead).action, "resync");
  assert.equal(reconcile(cur, { base: 5, rev: 6, cards: { put: [], order: ["zzz"] } }).action, "resync");
});

test("delta : isDelta et same", () => {
  assert.ok(isDelta({ base: 1, rev: 2 }));
  assert.ok(!isDelta({ rev: 2 }) && !isDelta(null) && !isDelta("x"));
  assert.ok(same({ a: [1, { b: 2 }] }, { a: [1, { b: 2 }] }));
  assert.ok(!same({ a: 1 }, { a: 1, b: 2 }) && !same([1], [1, 2]) && !same({ a: [] }, { a: {} }) && !same(null, {}));
});

test("delta : 500 cartes dont une change, une différence de quelques Kio calculée en quelques millisecondes", () => {
  const cards = Array.from({ length: 500 }, (_, i) => card(`p-${i}`, "building", { description: "x".repeat(300) }));
  const prev = snap(1, cards);
  const next = JSON.parse(JSON.stringify(snap(2, cards)));
  next.cards[250].step = "review";
  const t = performance.now();
  const delta = diffSnapshots(prev, next)!;
  const ms = performance.now() - t;
  assert.ok(ms < 100, `${ms.toFixed(1)} ms`);
  assert.ok(JSON.stringify(delta).length < 2000 && JSON.stringify(next).length > 200_000);
});
