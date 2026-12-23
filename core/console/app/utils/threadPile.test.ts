import { test } from "node:test";
import assert from "node:assert/strict";
import type { HomeThread, HomeThreadGroup } from "./home.ts";
import { pilePlace, pileShown, pileSuite } from "./threadPile.ts";

const th = (key: string, o: Partial<HomeThread> = {}): HomeThread => ({ key, type: "conversation", state: "director", agent: "Ravel", title: key, place: "", since: "", minutes: 1, session: `s-${key}`, ...o });
const group = (key: string, rows: HomeThread[]) => ({ key, rows }) as unknown as HomeThreadGroup;
const groups = [group("board:x", [th("a"), th("card:7", { card: 7 }), th("b")]), group("off", [th("c")])];

test("631:C5 the suite is the conversations drawn, from one group to the next: cards and folded groups are skipped", () => {
  assert.deepEqual(pileShown(groups, []), ["a", "b", "c"]);
  assert.deepEqual(pileShown(groups, ["board:x"]), ["c"]);
});

test("631:C5 the place counts from 1 and the ends have no way further", () => {
  assert.deepEqual(pilePlace(["a", "b"], "a"), { at: 1, of: 2, prev: null, next: "b" });
  assert.deepEqual(pilePlace(["a", "b"], "b"), { at: 2, of: 2, prev: "a", next: null });
  assert.deepEqual(pilePlace(["a"], "z"), { at: 0, of: 1, prev: null, next: "a" }, "apart from the suite: the way in is its first");
  assert.deepEqual(pilePlace([], "z"), { at: 0, of: 0, prev: null, next: null });
});

test("631:C7 what was closed while reading is out of the suite, but for the one shown", () => {
  assert.deepEqual(pileSuite(["a", "b", "c"], new Set(["b"]), "a", []), ["a", "c"]);
  assert.deepEqual(pileSuite(["a", "b", "c"], new Set(["c"]), "c", []), ["a", "b", "c"]);
});

test("a conversation that left the list keeps its place in the suite while it is read", () => {
  assert.deepEqual(pileSuite(["a", "c"], new Set(), "b", ["a", "b", "c"]), ["a", "b", "c"]);
  assert.deepEqual(pileSuite(["b", "c"], new Set(), "a", ["a", "b", "c"]), ["a", "b", "c"]);
  assert.deepEqual(pileSuite(["a"], new Set(), null, ["a"]), ["a"]);
});
