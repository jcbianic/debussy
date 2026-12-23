import { test } from "node:test";
import assert from "node:assert/strict";
import { shiftScore, shiftSources, shiftTable, withoutArrivalFold } from "./shift.mjs";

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

// The sidebar folding as a wide page arrives follows the click: the first shift after it is not counted when it is that fold and nothing else.
const src = (node, more = {}) => ({ node, dx: 0, dy: 0, shell: false, left: false, ...more });
const fold = { value: 0.2, time: 1060, sources: [src("div.shell__col", { dx: -236, shell: true }), src("nav.rail__nav", { dy: 40, shell: true }), src("board-tools", { dx: 426, left: true })] };

test("the first shift after the click is dropped when its sources are the shell's column, the sidebar and the page being left", () => {
  const later = { value: 0.05, time: 1500, sources: [src("card-version-1")] };
  assert.deepEqual(withoutArrivalFold([fold, later], 1000), [later]);
});

test("a first shift with a source of the page arriving, or with no shell column among its sources, is kept", () => {
  const arriving = { ...fold, sources: [...fold.sources, src("card-version-1")] };
  assert.deepEqual(withoutArrivalFold([arriving], 1000), [arriving]);
  const noFold = { value: 0.1, time: 1060, sources: [src("nav.rail__nav", { shell: true })] };
  assert.deepEqual(withoutArrivalFold([noFold], 1000), [noFold]);
});

test("the shell answered the click before the fold, all or part of what it moved gone since: the fold is dropped, that shift is counted", () => {
  const crumbs = { value: 0.001, time: 1030, sources: [src("span.crumbs__cur", { dx: 112, shell: true }), src("?", { dx: 10 })] };
  assert.deepEqual(withoutArrivalFold([crumbs, fold], 1000), [crumbs]);
  const unknown = { value: 0.1, time: 1030, sources: [src("?", { dx: 10 })] };
  assert.deepEqual(withoutArrivalFold([unknown, fold], 1000), [unknown]);
  const unsaid = { value: 0.1, time: 1030, sources: [] };
  assert.deepEqual(withoutArrivalFold([unsaid, fold], 1000), [unsaid, fold]);
});

test("only the first shift after the click can be the fold: a second one that looks like it is kept; shifts before the click are not touched", () => {
  const before = { value: 0.3, time: 900, sources: [src("page-rail")] };
  const again = { ...fold, time: 1400 };
  assert.deepEqual(withoutArrivalFold([before, fold, again], 1000), [before, again]);
});

test("the shell alone may have moved before the fold, which is counted; anything else before it keeps the fold", () => {
  const crumbs = { value: 0.001, time: 1010, sources: [src("span.crumbs__cur", { shell: true })] };
  const later = { ...fold, time: 1300 };
  assert.deepEqual(withoutArrivalFold([crumbs, later], 1000), [crumbs]);
  const page = { value: 0.1, time: 1010, sources: [src("card-version-1")] };
  assert.deepEqual(withoutArrivalFold([page, later], 1000), [page, later]);
});
