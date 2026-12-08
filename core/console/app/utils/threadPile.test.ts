import { test } from "node:test";
import assert from "node:assert/strict";
import type { HomeThread } from "./home.ts";
import { pileOpen, pilePlace, pileStep, pileSuite } from "./threadPile.ts";

const th = (key: string, o: Partial<HomeThread> = {}): HomeThread => ({ key, type: "conversation", state: "director", agent: "Ravel", title: key, place: "", since: "", minutes: 1, session: `s-${key}`, ...o });
const known = (...ts: HomeThread[]) => new Map(ts.map((t) => [t.key, t]));

test("the suite is the list seen at the opening; a card opens on its page, so it is left out and not counted", () => {
  const [a, l, b] = [th("a"), th("l", { type: "learning", card: 7 }), th("b")];
  const pile = pileOpen([a, l, b], "a");
  assert.deepEqual(pileSuite(pile, known(a, l, b)), ["a", "b"]);
  assert.equal(pilePlace(pileSuite(pile, known(a, l, b)), "b")!.of, 2);
});

test("the place counts from 1 and the ends have no way further", () => {
  const suite = ["a", "b", "c"];
  assert.deepEqual(pilePlace(suite, "a"), { at: 1, of: 3, prev: null, next: "b" });
  assert.deepEqual(pilePlace(suite, "c"), { at: 3, of: 3, prev: "b", next: null });
  assert.equal(pilePlace(suite, "z"), null);
  assert.equal(pileStep(suite, "a", -1), "a");
  assert.equal(pileStep(suite, "c", 1), "c");
  assert.equal(pileStep(suite, "a", 1), "b");
});

test("a thread that changes state, and so its rank in the list, keeps its place in the suite", () => {
  const [a, b, c] = [th("a"), th("b"), th("c")];
  const pile = pileOpen([a, b, c], "a");
  const after = known(a, th("b", { state: "agent" }), c);   // b was answered: it would now sort below c
  assert.deepEqual(pileSuite(pile, after), ["a", "b", "c"]);
});

test("a thread the reads no longer know is left out of the suite", () => {
  const [a, b] = [th("a"), th("b")];
  assert.deepEqual(pileSuite(pileOpen([a, b], "a"), known(a)), ["a"]);
});
