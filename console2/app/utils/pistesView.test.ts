import { test } from "node:test";
import assert from "node:assert/strict";
import { chosenNote, currentPiste, otherPiste, presentPistes, screenAt, screenCount, sentNote, stepIndex } from "./pistesView.ts";
import type { ArtifactComment, Piste, PisteSet } from "../data/types.ts";
import { cardMode } from "./cardMode.ts";

const piste = (id: string, screens = 0): Piste => ({ id, title: id, summary: "", pros: [], cons: [], screens: Array.from({ length: screens }, (_, i) => ({ id: `${id}${i}`, name: `s${i}` })) }) as unknown as Piste;
const set = (chosen?: string): PisteSet => ({ question: "?", pistes: [piste("a", 2), piste("b", 3), piste("c")], chosen }) as unknown as PisteSet;
const note = (id: string, target: string, scope = "piste"): ArtifactComment => ({ id, scope, target, text: "t", status: "draft" }) as unknown as ArtifactComment;
const facts = (over = {}) => ({ set: set(), mode: cardMode(false), canPick: true, sending: false, comments: [], draftCount: 0, ...over });

test("sur un cœur, une piste choisie verrouille toutes les autres ; pendant l'envoi aussi", () => {
  assert.deepEqual(presentPistes(facts()).locked, { a: false, b: false, c: false });
  assert.deepEqual(presentPistes(facts({ set: set("a") })).locked, { a: true, b: true, c: true });
  assert.deepEqual(presentPistes(facts({ sending: true })).locked, { a: true, b: true, c: true });
});

test("en démo, seule la piste déjà choisie est verrouillée (le choix se change)", () => {
  assert.deepEqual(presentPistes(facts({ mode: cardMode(true), set: set("b") })).locked, { a: false, b: true, c: false });
  assert.deepEqual(presentPistes(facts({ mode: cardMode(true), set: set("b"), sending: true })).locked, { a: false, b: true, c: false });
});

test("piste choisie et note du choix unique (cœur, rien de choisi)", () => {
  assert.equal(presentPistes(facts({ set: set("b") })).chosen?.id, "b");
  assert.equal(presentPistes(facts()).chosen, undefined);
  assert.equal(presentPistes(facts()).singleChoiceNote, true);
  assert.equal(presentPistes(facts({ set: set("a") })).singleChoiceNote, false);
  assert.equal(presentPistes(facts({ mode: cardMode(true) })).singleChoiceNote, false);
});

test("les retours se rangent par piste, ceux d'autres portées sont ignorés", () => {
  const vm = presentPistes(facts({ comments: [note("1", "a"), note("2", "b"), note("3", "a"), note("4", "a", "screen")] }));
  assert.deepEqual(vm.commentsOf.a!.map((c) => c.id), ["1", "3"]);
  assert.deepEqual(vm.commentsOf.b!.map((c) => c.id), ["2"]);
  assert.deepEqual(vm.commentsOf.c, []);
});

test("pas de piste : tout est vide", () => {
  const vm = presentPistes(facts({ set: undefined }));
  assert.deepEqual([vm.pistes, vm.chosen, vm.locked], [[], undefined, {}]);
});

test("piste courante et piste comparée", () => {
  const ps = set().pistes;
  assert.equal(currentPiste(ps, "b")?.id, "b");
  assert.equal(currentPiste(ps, "zz")?.id, "a");
  assert.equal(otherPiste(ps, "c", currentPiste(ps, "a"))?.id, "c");
  assert.equal(otherPiste(ps, "a", currentPiste(ps, "a"))?.id, "b");   // pas elle-même
  assert.equal(otherPiste(ps, "", currentPiste(ps, "b"))?.id, "a");
  assert.equal(otherPiste([piste("a")], "", piste("a")), undefined);
});

test("explorateur : nombre d'écrans, écran courant, pas avec bouclage", () => {
  const [a, b] = [piste("a", 2), piste("b", 3)];
  assert.deepEqual([screenCount(a, b, false), screenCount(a, b, true), screenCount(a, undefined, true), screenCount(undefined, undefined, false)], [2, 3, 2, 0]);
  assert.equal(screenAt(a, 1)?.id, "a1");
  assert.equal(screenAt(a, 9)?.id, "a1");   // bornée
  assert.equal(screenAt(piste("c"), 0), undefined);
  assert.deepEqual([stepIndex(0, -1, 3), stepIndex(2, 1, 3), stepIndex(1, 1, 3), stepIndex(0, 1, 1)], [2, 0, 2, 0]);
});

test("notes de toast", () => {
  assert.match(chosenNote(cardMode(true)), /cadrage/);
  assert.match(chosenNote(cardMode(false)), /ne relance rien/);
  assert.deepEqual([sentNote(1), sentNote(3)], ["1 retour renvoyé à la session", "3 retours renvoyés à la session"]);
});
