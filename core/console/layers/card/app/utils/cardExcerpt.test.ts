import { test } from "node:test";
import assert from "node:assert/strict";
import { cardExcerptSpan } from "./cardExcerpt.ts";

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
