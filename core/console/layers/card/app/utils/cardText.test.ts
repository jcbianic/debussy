import { test } from "node:test";
import assert from "node:assert/strict";
import { cardTextUnits, cardUnitAt, cardUnitRange, cardUnitStep, cardNotesByUnit } from "./cardText.ts";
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
