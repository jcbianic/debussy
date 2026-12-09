import { test } from "node:test";
import assert from "node:assert/strict";
import { cardViews, cardViewShown, cardViewsOf, cardTextUnits, cardUnitAt, cardUnitRange, cardUnitStep, cardNotesByUnit } from "./cardText.ts";
const TEXT = ["# Titre", "", "Un para", "graphe.", "", "- a", "  - b", "- c", "", "```", "x", "```"];

test("a text's units: a line each in Source, a block or an item each in Formatted, on the lines the brick counts", () => {
  assert.deepEqual(cardTextUnits(["a", "", "b"], false), [{ from: 1, to: 1 }, { from: 2, to: 2 }, { from: 3, to: 3 }]);
  assert.deepEqual(cardTextUnits(TEXT, true), [{ from: 1, to: 1 }, { from: 3, to: 4 }, { from: 6, to: 6 }, { from: 7, to: 7 }, { from: 8, to: 8 }, { from: 10, to: 12 }]);
});

test("a line belongs to the first unit that ends at or after it, the last one past the end", () => {
  const units = cardTextUnits(TEXT, true);
  assert.deepEqual([1, 2, 4, 5, 9, 12, 40].map((n) => cardUnitAt(units, n)), [0, 1, 1, 2, 5, 5, 5]);
  assert.equal(cardUnitAt([], 3), -1);
});

test("a range goes from the first line of a unit to the last of another, in order", () => {
  assert.deepEqual(cardUnitRange({ from: 6, to: 6 }, { from: 3, to: 4 }), { line: 3, end_line: 6 });
});

test("− and + move the end of a range by a unit, the first unit staying", () => {
  const units = cardTextUnits(TEXT, true);
  assert.deepEqual(cardUnitStep(units, { line: 3, end_line: 4 }, 1), { line: 3, end_line: 6 });
  assert.deepEqual(cardUnitStep(units, { line: 3, end_line: 6 }, -1), { line: 3, end_line: 4 });
  const one = { line: 3, end_line: 4 };
  assert.equal(cardUnitStep(units, one, -1), one);
  const last = { line: 10, end_line: 12 };
  assert.equal(cardUnitStep(units, last, 1), last);
});

test("a note sits under the unit that holds its last line", () => {
  const units = cardTextUnits(TEXT, true);
  const notes = [{ line: 1, end_line: 4, id: "a" }, { line: 6, id: "b" }, { line: 2, end_line: 2, id: "c" }];
  const by = cardNotesByUnit(units, notes);
  assert.deepEqual([...by].map(([from, n]) => [from, n.map((x) => x.id)]), [[3, ["a", "c"]], [6, ["b"]]]);
});

test("415:C1 cardViews gives two views for a markdown with no revision, three with one", () => {
  assert.deepEqual(cardViews(true, false), ["formatted", "source"]);
  assert.deepEqual(cardViews(true, true), ["formatted", "source", "changes"]);
});

test("415:C1 a text that is no markdown offers Source and Changements only when it has a revision, and nothing otherwise", () => {
  assert.deepEqual(cardViews(false, true), ["source", "changes"]);
  assert.deepEqual(cardViews(false, false), []);
});

test("a view the version does not offer falls back on its first one", () => {
  assert.equal(cardViewShown("changes", ["formatted", "source"]), "formatted");
  assert.equal(cardViewShown("source", ["formatted", "source", "changes"]), "source");
  assert.equal(cardViewShown("formatted", ["source", "changes"]), "source");
  assert.equal(cardViewShown("formatted", []), "formatted");
});

const D = (id: number, name: string, pruned = false) => ({ id, name, pruned });
const REV = { revision: { against: 1, added: 1, removed: 0, rows: [] } };

test("415:C1 the views a version offers are those of its texts, null while a text's source is not read, none for what is no text", () => {
  assert.deepEqual(cardViewsOf([D(1, "a.md")], "file", { 1: { lines: [] } }), ["formatted", "source"]);
  assert.deepEqual(cardViewsOf([D(1, "a.md")], "file", { 1: { lines: [], ...REV } }), ["formatted", "source", "changes"]);
  assert.deepEqual(cardViewsOf([D(1, "a.md")], "file", {}), null);
  assert.deepEqual(cardViewsOf([D(1, "a.md")], "prototype", {}), ["formatted", "source"], "a form with no margin is never read");
  assert.deepEqual(cardViewsOf([D(1, "a.txt")], "file", { 1: { lines: [] } }), []);
  assert.deepEqual(cardViewsOf([D(1, "a.txt")], "file", { 1: { lines: [], ...REV } }), ["source", "changes"]);
  assert.deepEqual(cardViewsOf([D(1, "a.png"), D(2, "b.md", true)], "file", {}), []);
});
