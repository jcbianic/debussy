// What `pages.mjs` decides without a browser: the median and max of a series, the page × mode table, the alone / burst ratio, and the verdicts of H3, H4 and H5 (card 577, T0).
import { test } from "node:test";
import assert from "node:assert/strict";
import { median, summary, pagesTable, contention, verdictH3, verdictH4, verdictH5, CONTENTION_RATIO, WAITS_SLOW_MS, BUNDLE_COLD_GAP_MS, BUNDLE_CLIENT_MS } from "./pages.mjs";

test("the median of a series is its middle value, the mean of the two middle ones when even; the max is its largest", () => {
  assert.equal(median([5, 1, 3]), 3);
  assert.equal(median([4, 1, 3, 2]), 2.5);
  assert.deepEqual(summary([120, 100, 900, 110, 105]), { median: 110, max: 900 });
  assert.deepEqual(summary([]), { median: null, max: null });
});

test("the table has a line a page and a column a mode, `-` where a mode was not measured", () => {
  const lines = pagesTable([
    { page: "home", mode: "full", median: 812, max: 950 },
    { page: "home", mode: "nav", median: 240, max: 300 },
    { page: "plan", mode: "full", median: 2100, max: 2600 },
  ]).split("\n");
  assert.equal(lines.length, 3);   // header and two pages
  assert.match(lines[0], /^page\s+full\s+nav\s+cold$/);
  assert.match(lines[1], /^home\s+812 \/ 950\s+240 \/ 300\s+-$/);
  assert.match(lines[2], /^plan\s+2100 \/ 2600\s+-\s+-$/);
});

test("the contention is the burst's median over the lone read's, per read", () => {
  const rows = contention({ "GET /instance/upkeep": [500, 520, 480], "GET /sessions": [20, 30, 25] }, { "GET /instance/upkeep": [1500, 1600, 1550], "GET /sessions": [26, 24, 25] });
  assert.deepEqual(rows, [
    { read: "GET /instance/upkeep", alone: 500, burst: 1550, ratio: 3.1 },
    { read: "GET /sessions", alone: 25, burst: 25, ratio: 1 },
  ]);
});

test("H3 is confirmed when a read of the shell takes CONTENTION_RATIO times longer in the burst than alone, else rejected, and not measured when no read was", () => {
  assert.equal(verdictH3([{ read: "a", alone: 100, burst: 100 * CONTENTION_RATIO, ratio: CONTENTION_RATIO }]).confirmed, true);
  assert.equal(verdictH3([{ read: "a", alone: 100, burst: 120, ratio: 1.2 }]).confirmed, false);
  assert.equal(verdictH3([]).confirmed, null);
});

// A read is `{ start, end }` in ms from the click; the content shows at `content`.
test("H4 is confirmed when the content never shows before the end of the slowest read it waited on, that read being long", () => {
  const waits = verdictH4({ content: 1900, reads: [{ start: 10, end: 300 }, { start: 20, end: 1850 }] });
  assert.deepEqual(waits, { gap: 50, slowest: 1850, confirmed: true });
  assert.equal(verdictH4({ content: 1900, reads: [{ start: 20, end: 1900 }] }).confirmed, true);   // the content right at the end of the read
});

test("H4 is rejected when a read started before the content ends after it, or when the slowest read is short", () => {
  assert.equal(verdictH4({ content: 300, reads: [{ start: 20, end: 1200 }] }).confirmed, false);
  assert.equal(verdictH4({ content: 300, reads: [{ start: 20, end: 1200 }] }).gap, -900);
  assert.equal(verdictH4({ content: 400, reads: [{ start: 10, end: WAITS_SLOW_MS - 1 }] }).confirmed, false);
});

test("H4 leaves out the polls that started after the content showed, and is not measured with no read", () => {
  assert.equal(verdictH4({ content: 1000, reads: [{ start: 10, end: 900 }, { start: 1200, end: 2600 }] }).confirmed, true);
  assert.equal(verdictH4({ content: 1000, reads: [{ start: 1200, end: 2600 }] }).confirmed, null);
  assert.equal(verdictH4({ content: 1000, reads: [] }).confirmed, null);
});

test("H5 is rejected unless the cold load is much slower than the warm one, or the content is long after the document's first byte", () => {
  assert.equal(verdictH5({ cold: 900, warm: 800, content: 1000, responseStart: 900 }).confirmed, false);
  assert.equal(verdictH5({ cold: 800 + BUNDLE_COLD_GAP_MS, warm: 800, content: 1000, responseStart: 900 }).confirmed, true);
  assert.equal(verdictH5({ cold: 900, warm: 800, content: 300 + BUNDLE_CLIENT_MS, responseStart: 300 }).confirmed, true);
});
