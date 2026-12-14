// What `shift.mjs` decides without a browser: the score of the shifts in a window, their main sources, and the table of the report.
import { test } from "node:test";
import assert from "node:assert/strict";
import { shiftScore, shiftSources, shiftTable } from "./shift.mjs";

const a = { value: 0.01, time: 100, sources: [{ node: "page-rail", dx: -200, dy: 0 }] };
const b = { value: 0.03, time: 900, sources: [{ node: "div.col", dx: 0, dy: 40 }, { node: "page-rail", dx: -10, dy: 0 }] };
const late = { value: 0.5, time: 4000, sources: [] };

test("the score is the sum of the shifts inside the window, the ones outside ignored", () => {
  assert.equal(shiftScore([a, b, late], 0, 3000).toFixed(2), "0.04");
  assert.equal(shiftScore([a, b, late], 500, 3000).toFixed(2), "0.03");
  assert.equal(shiftScore([], 0, 3000), 0);
});

test("the window is half open: a shift at `until` belongs to the next window", () => {
  assert.equal(shiftScore([{ value: 0.1, time: 3000, sources: [] }], 0, 3000), 0);
  assert.equal(shiftScore([{ value: 0.1, time: 0, sources: [] }], 0, 3000), 0.1);
});

test("the sources are summed by node, the largest mover first, only the shifts of the window", () => {
  assert.deepEqual(shiftSources([a, b, late], 0, 3000, 2), [
    { node: "page-rail", moved: 210, shifts: 2 },
    { node: "div.col", moved: 40, shifts: 1 },
  ]);
  assert.equal(shiftSources([a, b], 0, 3000, 1).length, 1);
});

test("the table has a line a screen, with its score and its main source", () => {
  const rows = [
    { screen: "board@1200/direct", score: 0.0412, sources: [{ node: "page-rail", moved: 210, shifts: 2 }] },
    { screen: "home@1440/direct", score: 0, sources: [] },
  ];
  const lines = shiftTable(rows).split("\n");
  assert.equal(lines.length, 2);
  assert.match(lines[0], /^board@1200\/direct\s+0\.041\s+page-rail 210px/);
  assert.match(lines[1], /^home@1440\/direct\s+0\.000\s+-$/);
});
