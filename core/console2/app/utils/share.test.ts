import { test } from "node:test";
import assert from "node:assert/strict";
import { share } from "./share.ts";

const card = (task: string, step = "framing", extra: object = {}) => ({ task, step, framing: { version: 1, fields: { title: `t-${task}` } }, ...extra });

test("share : deux valeurs égales rendent exactement la précédente", () => {
  const prev = { rev: 1, cards: [card("a"), card("b")], steps: [{ id: "x" }] };
  const next = JSON.parse(JSON.stringify(prev));
  assert.equal(share(prev, next), prev);
});

test("share : seule la carte qui change est neuve, tout le reste garde son identité", () => {
  const prev = { rev: 1, at: "t0", cards: [card("a"), card("b"), card("c")], steps: [{ id: "x" }] };
  const next = JSON.parse(JSON.stringify(prev));
  next.rev = 2;
  next.cards[1].step = "building";
  const out = share(prev, next);
  assert.notEqual(out, prev);
  assert.equal(out.rev, 2);
  assert.equal(out.steps, prev.steps);
  assert.notEqual(out.cards, prev.cards);
  assert.equal(out.cards[0], prev.cards[0]);
  assert.equal(out.cards[2], prev.cards[2]);
  assert.notEqual(out.cards[1], prev.cards[1]);
  assert.equal(out.cards[1]!.step, "building");
  assert.equal(out.cards[1]!.framing, prev.cards[1]!.framing, "jusque dans la carte : ce qui n'a pas changé est partagé");
});

test("share : une carte insérée ou retirée ne fait pas perdre le partage des autres (appariées par `task`)", () => {
  const prev = { cards: [card("a"), card("b"), card("c")] };
  const inserted = share(prev, { cards: [card("n"), card("a"), card("b"), card("c")] });
  assert.equal(inserted.cards.length, 4);
  assert.deepEqual(inserted.cards.map((c) => c.task), ["n", "a", "b", "c"]);
  assert.equal(inserted.cards[1], prev.cards[0]);
  assert.equal(inserted.cards[3], prev.cards[2]);
  const removed = share(prev, { cards: [card("a"), card("c")] });
  assert.equal(removed.cards[0], prev.cards[0]);
  assert.equal(removed.cards[1], prev.cards[2]);
  const reordered = share(prev, { cards: [card("c"), card("a"), card("b")] });
  assert.equal(reordered.cards[0], prev.cards[2]);
  assert.notEqual(reordered.cards, prev.cards, "l'ordre a changé : le tableau est neuf");
});

test("share : une clé ajoutée, retirée ou changée de type est vue ; null, undefined et types différents passent", () => {
  assert.deepEqual(share({ a: 1 }, { a: 1, b: 2 }), { a: 1, b: 2 });
  assert.deepEqual(share({ a: 1, b: 2 }, { a: 1 }), { a: 1 });
  assert.deepEqual(share({ a: [1] }, { a: { x: 1 } }), { a: { x: 1 } });
  assert.deepEqual(share({ a: { x: 1 } }, { a: [1] }), { a: [1] });
  assert.deepEqual(share({ a: null }, { a: { x: 1 } }), { a: { x: 1 } });
  assert.equal(share(undefined, null), null);
  assert.equal(share(null, 3), 3);
  const prev = { a: undefined };
  assert.notEqual(share(prev, {}), prev, "une clé absente n'est pas une clé à undefined");
});

test("share : ne mute ni l'ancien ni le nouveau, et le résultat est égal en valeur au nouveau", () => {
  const prev = { cards: [card("a"), card("b")], n: 1 };
  const next = { cards: [card("a", "building"), card("b")], n: 2 };
  const frozenPrev = JSON.stringify(prev), frozenNext = JSON.stringify(next);
  const out = share(prev, next);
  assert.equal(JSON.stringify(prev), frozenPrev);
  assert.equal(JSON.stringify(next), frozenNext);
  assert.deepEqual(out, next);
});

test("share : un snapshot de 500 cartes dont une change se partage en quelques millisecondes", () => {
  const cards = Array.from({ length: 500 }, (_, i) => card(`p-${i}`, "building", { description: "x".repeat(200) }));
  const prev = { rev: 1, cards };
  const next = JSON.parse(JSON.stringify({ rev: 2, cards }));
  next.cards[250].step = "review";
  const t = performance.now();
  const out = share(prev, next);
  assert.ok(performance.now() - t < 100, "borné");
  assert.equal(out.cards.filter((c: unknown, i: number) => c === prev.cards[i]).length, 499);
});
