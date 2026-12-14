import { test } from "node:test";
import assert from "node:assert/strict";
import { cardExcerptNth, cardExcerptSpan } from "./cardExcerpt.ts";

test("415:T7 the excerpt is found in the text of a unit: its bounds", () => {
  const text = "Le cadrage promet trois choses.";
  const at = cardExcerptSpan(text, "trois choses");
  assert.deepEqual(at, { start: 18, end: 30 });
  assert.equal(text.slice(at!.start, at!.end), "trois choses");
});

test("415:T7 an excerpt the text does not hold is none", () => {
  assert.equal(cardExcerptSpan("Le cadrage promet.", "autre chose"), null);
  assert.equal(cardExcerptSpan("Le cadrage promet.", "  "), null);
});

test("415:T7 white space is the same whatever its kind or its length, and the bounds stay the text's own", () => {
  const text = "un\n  deux   trois\nquatre";
  const at = cardExcerptSpan(text, "deux trois quatre");
  assert.equal(text.slice(at!.start, at!.end), "deux   trois\nquatre");
  assert.deepEqual(cardExcerptSpan("a b", "  a\n\tb "), { start: 0, end: 3 });
});

test("524:C9 the nth occurrence is found, and the rank of an occurrence is counted from its place", () => {
  const text = "très bien, très largement";
  assert.deepEqual(cardExcerptSpan(text, "très", 1), { start: 0, end: 4 });
  assert.deepEqual(cardExcerptSpan(text, "très", 2), { start: 11, end: 15 });
  assert.equal(cardExcerptSpan(text, "très", 3), null);
  assert.equal(cardExcerptNth(text, "très", 11), 2);
  assert.equal(cardExcerptNth(text, "très", 0), 1);
});

test("524:C9 occurrences that overlap do not count, and white space is squeezed as it is when searching", () => {
  assert.deepEqual(cardExcerptSpan("aaa", "aa", 1), { start: 0, end: 2 });
  assert.equal(cardExcerptSpan("aaa", "aa", 2), null);
  assert.equal(cardExcerptNth("aaaa", "aa", 2), 2);
  const text = "un très\n\n  bien, un   très\nbien";
  assert.equal(text.slice(cardExcerptSpan(text, "très bien", 2)!.start), "très\nbien");
  assert.equal(cardExcerptNth(text, "très bien", text.lastIndexOf("très")), 2);
});
