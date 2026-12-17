import { test } from "node:test";
import assert from "node:assert/strict";
import { cardMarginStack, cardMarginLayout, cardMarginFils, cardMarginCurrent } from "./cardMargin.ts";

test("a lone note is level with its block", () => {
  assert.deepEqual(cardMarginStack([120], [40], 8), [120]);
});
test("the second of two close notes goes under the first, with the gap", () => {
  assert.deepEqual(cardMarginStack([100, 110], [50, 30], 8), [100, 158]);
});
test("notes that clear each other stay where their blocks are", () => {
  assert.deepEqual(cardMarginStack([0, 200], [40, 40], 8), [0, 200]);
});
test("the order is kept: a pushed note pushes the next", () => {
  assert.deepEqual(cardMarginStack([0, 10, 20], [30, 30, 30], 10), [0, 40, 80]);
});
test("no note, nothing", () => {
  assert.deepEqual(cardMarginStack([], [], 8), []);
});

// The layout on a band: 0..1000, a docked line is 30 px, the gap 8, at most 4 per edge.
const RULES = { bar: 0, row: 30, gap: 8, max: 4 };
const BAND = { top: 100, bottom: 1100 };
const item = (top: number, height = 60, bottom = top + 20) => ({ top, bottom, height });
const tops = (xs: { top: number }[]) => xs.map((x) => x.top);

test("a lone thread on the band is level with the top of its passage, even a passage of four blocks", () => {
  const [s] = cardMarginLayout([item(400, 60, 520)], BAND, RULES);
  assert.deepEqual(s, { top: 400, hidden: false, rank: 1 });
});
test("the next thread is pushed 8px under the one before", () => {
  const s = cardMarginLayout([item(400), item(410)], BAND, RULES);
  assert.deepEqual(tops(s), [400, 468]);
});
test("a passage already read is docked up, one to come is docked down", () => {
  const s = cardMarginLayout([item(10), item(500), item(1500)], BAND, RULES);
  assert.deepEqual(s.map((x) => x.dock), ["up", undefined, "down"]);
  assert.equal(s[0]!.top, 100);
  assert.equal(s[2]!.top, 1100 - 30);
});
test("a passage that crosses the top of the band stays a thread, never above the head", () => {
  const s = cardMarginLayout([item(50, 60, 300)], BAND, RULES);
  assert.deepEqual(s[0], { top: 100, hidden: false, rank: 1 });
});
test("of five passages read, the four nearest are shown and the fifth is hidden", () => {
  const s = cardMarginLayout([0, 1, 2, 3, 4].map((i) => item(i * 10)), BAND, RULES);
  assert.deepEqual(s.map((x) => x.hidden), [true, false, false, false, false]);
  assert.deepEqual(tops(s.slice(1)), [100, 138, 176, 214]);
});
test("of five passages to come, the four nearest are shown at the bottom, the fifth is hidden", () => {
  const s = cardMarginLayout([0, 1, 2, 3, 4].map((i) => item(2000 + i * 10)), BAND, RULES);
  assert.deepEqual(s.map((x) => x.hidden), [false, false, false, false, true]);
  assert.deepEqual(tops(s.slice(0, 4)), [1100 - 4 * 30 - 3 * 8, 1100 - 3 * 30 - 2 * 8, 1100 - 2 * 30 - 8, 1100 - 30]);
});
test("a thread that does not fit above the lines to come goes down with them", () => {
  const s = cardMarginLayout([item(1000, 200, 1050), item(1500)], BAND, RULES);
  assert.deepEqual(s.map((x) => x.dock), ["down", "down"]);
  assert.deepEqual(s.map((x) => x.rank), [1, 2]);
});
test("the thread kept (the field) is never docked and has no rank", () => {
  const s = cardMarginLayout([{ ...item(10), keep: true }, { ...item(1500), keep: true }], BAND, RULES);
  assert.deepEqual(s.map((x) => [x.dock, x.hidden, x.rank]), [[undefined, false, 0], [undefined, false, 0]]);
});
test("a band without height holds nothing but lines, and does not fail", () => {
  const s = cardMarginLayout([item(10), item(500), item(900)], { top: 500, bottom: 500 }, RULES);
  assert.ok(s.every((x) => x.dock));
  assert.deepEqual(cardMarginLayout([], { top: 0, bottom: 0 }, RULES), []);
});

test("two comments ending on the same block make one thread, anchored on the smallest first line, in the text's order", () => {
  const units = [{ from: 1, to: 2 }, { from: 3, to: 4 }, { from: 5, to: 9 }, { from: 10, to: 10 }] as never[];
  const by = new Map([[10, [{ line: 6, end_line: 10 }, { line: 5 }]], [3, [{ line: 3 }]]]);
  assert.deepEqual(cardMarginFils(units, by), [{ key: 3, at: 3, last: 3, line: 3, end: 3 }, { key: 10, at: 5, last: 10, line: 5, end: 10 }]);
});

test("03 the current thread is the last whose passage starts above the line, one that starts exactly on it counts, -1 before the first", () => {
  assert.equal(cardMarginCurrent([300, 500, 900], 100), -1);
  assert.equal(cardMarginCurrent([300, 500, 900], 300), 0);
  assert.equal(cardMarginCurrent([300, 500, 900], 800), 1);
  assert.equal(cardMarginCurrent([300, 500, 900], 5000), 2);
  assert.equal(cardMarginCurrent([], 5000), -1);
});
test("03 the bar heads the band: the threads start 8px under it", () => {
  const [a, b] = cardMarginLayout([item(100), item(150)], BAND, { ...RULES, bar: 32 });
  assert.equal(a!.top, 100 + 32 + 8);
  assert.equal(b!.top, 140 + 60 + 8);
});
test("03 the current thread is never docked: the one passed it keeps, the threads on the band before it go up when it must", () => {
  // thread 0 wholly above the band, but current: kept whole at the head
  const kept = cardMarginLayout([item(20, 60, 60), item(400)], BAND, { ...RULES, current: 0 });
  assert.equal(kept[0]!.dock, undefined);
  assert.equal(kept[0]!.top, 100);
  // four on the band and a tall current last, lines to come below: it does not fit, so the threads before it go up rather than it down
  const items = [item(150, 200), item(160, 200), item(170, 200), item(180, 200), item(190, 200), item(200, 200), item(2000)];
  const slots = cardMarginLayout(items, { top: 100, bottom: 600 }, { ...RULES, current: 5 });
  assert.equal(slots[5]!.dock, undefined, "the current is whole");
  assert.ok(slots.slice(0, 5).some((s) => s.dock === "up"), "some of those before it went up");
  assert.ok(slots[5]!.top + 200 <= 600, "and it fits");
});
