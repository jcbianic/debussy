import { test } from "node:test";
import assert from "node:assert/strict";
import { cardWalkthrough, type CardWalkthroughDeposit } from "./cardWalkthrough.ts";
import { cardWalkIsSeen, cardWalkSeenCount, cardWalkSeenRead, cardWalkSeenWith, cardWalkthroughSeenStore } from "./cardWalkthroughSeen.ts";
import { CHANGES } from "../../test/fixtures.ts";
import type { CardDiff } from "./cards.ts";

const anchor = (path: string, line: number, end = line) => ({ path, side: "new", line, end });
const step = (over: Record<string, unknown> = {}) => ({ title: "Un", line: 3, why: "Parce que.", attention: "", anchors: [anchor("notes.md", 1, 2)], contexts: [], ...over });
const diff = (outdated: CardDiff["outdated"] = [], files = CHANGES) => ({ card: 42, branch: "b", files, sources: [], outdated }) as CardDiff;
const walk = (steps: unknown[], d = diff()) => cardWalkthrough({ id: 7, steps } as unknown as CardWalkthroughDeposit, d).steps;
const two = [step(), step({ title: "Deux", anchors: [anchor("core/tri.py", 5)] })];

test("458:C5 a step stays read while its text and its anchored rows stay the same", () => {
  const steps = walk(two);
  const seen = cardWalkSeenWith([], steps, 0, true);
  assert.equal(cardWalkIsSeen(seen, walk(two)[0]!), true, "read again, as it was");
  assert.equal(cardWalkIsSeen(seen, steps[1]!), false, "the other is not");
});

test("458:C5 another why unchecks the step, and an anchor gone outdated too, the other steps keeping their check", () => {
  const seen = cardWalkSeenWith(cardWalkSeenWith([], walk(two), 0, true), walk(two), 1, true);
  const why = walk([step({ why: "Autre." }), two[1]]);
  assert.deepEqual(why.map((s) => cardWalkIsSeen(seen, s)), [false, true]);
  const moved = walk(two, diff([{ artifact: 7, step: 1, anchor: 1 }]));
  assert.deepEqual(moved.map((s) => cardWalkIsSeen(seen, s)), [false, true]);
});

test("458:C5 a step inserted before does not uncheck the following ones", () => {
  const seen = cardWalkSeenWith([], walk(two), 1, true);
  const inserted = walk([step({ title: "Neuf", why: "Nouveau." }), ...two]);
  assert.deepEqual(inserted.map((s) => cardWalkIsSeen(seen, s)), [false, false, true]);
});

test("a line near the anchor that changes does not uncheck its step", () => {
  const seen = cardWalkSeenWith([], walk(two), 1, true);
  const files = CHANGES.map((f) => (f.path === "core/tri.py" ? { ...f, rows: f.rows.map((r) => (r.kind === "ctx" ? { ...r, text: r.text + " // voisin" } : r)) } : f));
  assert.equal(cardWalkIsSeen(seen, walk(two, diff([], files))[1]!), true);
});

test("458:C5 a context that changes (its code quoted) unchecks the step", () => {
  const ctx = (body: string) => ({ path: "core/tri.py", line: 1, end: 2, body });
  const seen = cardWalkSeenWith([], walk([step({ contexts: [ctx("a = 1")] })]), 0, true);
  assert.equal(cardWalkIsSeen(seen, walk([step({ contexts: [ctx("a = 1")] })])[0]!), true);
  assert.equal(cardWalkIsSeen(seen, walk([step({ contexts: [ctx("a = 2")] })])[0]!), false);
});

test("a check made while the diff is not read keeps the fingerprints it does not recognise", () => {
  const steps = walk(two);
  const both = cardWalkSeenWith(cardWalkSeenWith([], steps, 0, true), steps, 1, true);
  const unread = walk(two, { ...diff(), files: [] } as CardDiff);   // the anchors are missing: no kept fingerprint matches
  assert.equal(cardWalkSeenCount(unread, both), 0);
  const marked = cardWalkSeenWith(both, unread, 0, true);
  assert.equal(cardWalkSeenCount(steps, marked), 2, "the other checks survive, and come back with the diff");
});

test("an unchecked step is no longer read, and what is kept stays bounded", () => {
  const steps = walk(two);
  const both = cardWalkSeenWith(cardWalkSeenWith(["gone"], steps, 0, true), steps, 1, true);
  assert.equal(cardWalkSeenCount(steps, both), 2);
  assert.ok(cardWalkSeenWith(Array.from({ length: 100 }, (_, i) => `f${i}`), steps, 0, true).length <= 40);
  const off = cardWalkSeenWith(both, steps, 0, false);
  assert.equal(cardWalkSeenCount(steps, off), 1);
});

test("what the browser holds unreadable, or not a list of strings, is nothing read", () => {
  assert.deepEqual(cardWalkSeenRead(null), []);
  assert.deepEqual(cardWalkSeenRead("{pas du json"), []);
  assert.deepEqual(cardWalkSeenRead('{"a":1}'), []);
  assert.deepEqual(cardWalkSeenRead('["a",3,"b"]'), ["a", "b"]);
  assert.equal(cardWalkthroughSeenStore("42"), "debussy:card:42:walk-seen");
});
