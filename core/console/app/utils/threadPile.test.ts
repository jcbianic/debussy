import { test } from "node:test";
import assert from "node:assert/strict";
import type { HomeThread } from "./home.ts";
import { pileArrive, pileClose, pileOpen, pilePlace, pileReplied, pileStep, pileSuite } from "./threadPile.ts";

const th = (key: string, o: Partial<HomeThread> = {}): HomeThread => ({ key, type: "conversation", state: "director", agent: "Ravel", title: key, place: "", since: "", minutes: 1, session: `s-${key}`, ...o });
const known = (...ts: HomeThread[]) => new Map(ts.map((t) => [t.key, t]));

test("423:C7 the suite is the list seen at the opening; a card opens on its page, so it is left out and not counted", () => {
  const [a, l, b] = [th("a"), th("l", { type: "learning", card: 7 }), th("b")];
  const pile = pileOpen([a, l, b], "a");
  assert.deepEqual(pileSuite(pile, known(a, l, b)), ["a", "b"]);
  assert.equal(pilePlace(pileSuite(pile, known(a, l, b)), "b")!.of, 2);
});

test("423:C2 the place counts from 1 and the ends have no way further", () => {
  const suite = ["a", "b", "c"];
  assert.deepEqual(pilePlace(suite, "a"), { at: 1, of: 3, prev: null, next: "b" });
  assert.deepEqual(pilePlace(suite, "c"), { at: 3, of: 3, prev: "b", next: null });
  assert.equal(pilePlace(suite, "z"), null);
  assert.equal(pileStep(suite, "a", -1), "a");
  assert.equal(pileStep(suite, "c", 1), "c");
  assert.equal(pileStep(suite, "a", 1), "b");
});

test("423:C3 423:C8 a thread that changes state, and so its rank in the list, keeps its place in the suite", () => {
  const [a, b, c] = [th("a"), th("b"), th("c")];
  const pile = pileOpen([a, b, c], "a");
  const after = known(a, th("b", { state: "agent" }), c);   // b was answered: it would now sort below c
  assert.deepEqual(pileSuite(pile, after), ["a", "b", "c"]);
});

test("a thread the reads no longer know is left out of the suite", () => {
  const [a, b] = [th("a"), th("b")];
  assert.deepEqual(pileSuite(pileOpen([a, b], "a"), known(a)), ["a"]);
});

const suiteOf = (pile: ReturnType<typeof pileOpen>, ...ts: HomeThread[]) => pileSuite(pile, known(...ts));

test("423:C4 423:C8 closing the 2nd of 3 shows the former 3rd, at « 2 / 2 »; the closed thread never comes back", () => {
  const ts = [th("a"), th("b"), th("c")];
  const pile = pileClose(pileOpen(ts, "b"), suiteOf(pileOpen(ts, "b"), ...ts), "b", "done");
  assert.equal(pile.at, "c");
  const suite = suiteOf(pile, ...ts);
  assert.deepEqual(suite, ["a", "c"]);
  assert.deepEqual(pilePlace(suite, "c"), { at: 2, of: 2, prev: "a", next: null });
});

test("423:C4 423:C8 closing the last thread leads to the end of the pile; a step back from there returns to the last one left", () => {
  const ts = [th("a"), th("b")];
  const open = pileOpen(ts, "b");
  const pile = pileClose(open, suiteOf(open, ...ts), "b", "dropped");
  assert.equal(pile.at, null);
  const suite = suiteOf(pile, ...ts);
  assert.equal(pileStep(suite, null, -1), "a");
  assert.equal(pileStep(suite, null, 1), null);
});

test("423:C8 closing the only thread leaves nothing in the pile", () => {
  const ts = [th("a")];
  const open = pileOpen(ts, "a");
  const pile = pileClose(open, suiteOf(open, ...ts), "a", "done");
  assert.equal(pile.at, null);
  assert.deepEqual(suiteOf(pile, ...ts), []);
  assert.equal(pileStep([], null, -1), null);
});

test("the tally counts what was done, dropped and replied, a thread replied once only", () => {
  const ts = [th("a"), th("b"), th("c")];
  let pile = pileOpen(ts, "a");
  pile = pileReplied(pileReplied(pile, "a"), "a");
  pile = pileClose(pile, suiteOf(pile, ...ts), "a", "done");
  pile = pileClose(pile, suiteOf(pile, ...ts), "b", "dropped");
  assert.deepEqual(pile.tally, { done: 1, dropped: 1, replied: ["a"] });
});

test("an arrival is added at the end of the pile, once, and what the pile already holds is no arrival", () => {
  const [a, b, c] = [th("a"), th("b"), th("c")];
  const pile = pileOpen([a, b], "a");
  const once = pileArrive(pile, ["c", "a", "b"], known(a, b, c));
  assert.deepEqual(once.rows, ["a", "b", "c"]);
  assert.deepEqual(pileSuite(once, known(a, b, c)), ["a", "b", "c"]);
  assert.equal(pileArrive(once, ["c", "a", "b"], known(a, b, c)), once, "the same arrival twice changes nothing");
});

test("under « Tout », a thread closed from the panel stays in the view but is no arrival: it stays out of the suite", () => {
  const [a, b] = [th("a"), th("b")];
  const closed = pileClose(pileOpen([a, b], "a"), ["a", "b"], "a", "done");
  const after = pileArrive(closed, ["a", "b"], known(th("a", { state: "closed" }), b));
  assert.equal(after, closed);
  assert.deepEqual(pileSuite(after, known(th("a", { state: "closed" }), b)), ["b"]);
});

test("at the end of the pile, the arrival becomes the thread shown; a card that arrives does not", () => {
  const [a, c, l] = [th("a"), th("c"), th("l", { type: "learning", card: 4 })];
  const end = pileClose(pileOpen([a], "a"), ["a"], "a", "done");
  assert.equal(end.at, null);
  assert.equal(pileArrive(end, ["a", "l"], known(a, l)).at, null);
  assert.equal(pileArrive(end, ["a", "l", "c"], known(a, l, c)).at, "c");
  const mid = pileOpen([a], "a");
  assert.equal(pileArrive(mid, ["a", "c"], known(a, c)).at, "a", "a pile still open keeps its thread");
});
