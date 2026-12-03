import { test } from "node:test";
import assert from "node:assert/strict";
import { cardLineCommentable, cardReviewQueue, cardSpanText, cardSpotRange, cardWholeCommentable } from "./cardReview.ts";
import type { CardDiffRow } from "./cards.ts";
test("only a file has a margin", () => {
  assert.ok(cardLineCommentable("file"));
  for (const form of ["captures", "prototype", "questionnaire", "link"]) assert.ok(!cardLineCommentable(form), form);
});

test("a link, a prototype, an image and a video take a comment on the whole; a questionnaire, a text, captures and a dag do not", () => {
  for (const form of ["link", "prototype", "server"]) assert.ok(cardWholeCommentable(form), form);
  assert.ok(cardWholeCommentable("file", { name: "ecran.png" }));
  assert.ok(cardWholeCommentable("file", { name: "demo.mp4" }));
  assert.ok(!cardWholeCommentable("file", { name: "notes.md" }));
  assert.ok(!cardWholeCommentable("file"));
  for (const form of ["questionnaire", "captures", "dag"]) assert.ok(!cardWholeCommentable(form, { name: "a.png" }), form);
});

const R = (kind: CardDiffRow["kind"], old: number | null, nw: number | null): CardDiffRow => ({ kind, old, new: nw, text: `t${old}/${nw}` });

const DIFF_ROWS = [R("hunk", null, null), R("ctx", 4, 4), R("del", 5, null), R("del", 6, null), R("add", null, 5), R("add", null, 6), R("add", null, 7), R("ctx", 8, 9), R("add", null, 11)];

test("a range of lines is the two ends put in order, on one side, with no line missing between them", () => {
  const n = (line: number) => ({ line, side: "new" as const });
  const o = (line: number) => ({ line, side: "old" as const });
  assert.deepEqual(cardSpotRange(DIFF_ROWS, n(5), n(7)), { line: 5, end_line: 7, side: "new" });
  assert.deepEqual(cardSpotRange(DIFF_ROWS, n(7), n(5)), { line: 5, end_line: 7, side: "new" }, "upwards is accepted");
  assert.deepEqual(cardSpotRange(DIFF_ROWS, n(6), n(6)), { line: 6, end_line: 6, side: "new" }, "one line is a range of one");
  assert.deepEqual(cardSpotRange(DIFF_ROWS, n(4), n(7)), { line: 4, end_line: 7, side: "new" }, "removed lines between are not in it");
  assert.deepEqual(cardSpotRange(DIFF_ROWS, o(5), o(6)), { line: 5, end_line: 6, side: "old" });
  assert.equal(cardSpotRange(DIFF_ROWS, n(5), o(6)), null, "two sides");
  assert.equal(cardSpotRange(DIFF_ROWS, n(9), n(11)), null, "a hole in the numbering (10)");
  assert.equal(cardSpotRange(DIFF_ROWS, n(5), n(30)), null, "an end outside the diff");
  assert.deepEqual(cardSpotRange(DIFF_ROWS, o(4), o(6)), { line: 4, end_line: 6, side: "old" }, "a context row has both numbers");
  assert.equal(cardSpotRange(DIFF_ROWS, o(6), o(8)), null, "old 7 is not in the diff");
});

test("a range is written as its first line alone, or as first–last", () => {
  assert.equal(cardSpanText({ line: 10 }), "10");
  assert.equal(cardSpanText({ line: 10, end_line: 10 }), "10");
  assert.equal(cardSpanText({ line: 10, end_line: 14 }), "10–14");
  assert.equal(cardSpanText({ line: 10, end_line: 14 }, "-"), "10-14");
});

test("a queue kept before ranges is read back, and a range that cannot be one is dropped", () => {
  const c = { path: "a.py", line: 3, side: "new", text: "x" };
  const kept = cardReviewQueue(JSON.stringify([c, { ...c, end_line: 5 }, { ...c, end_line: 3 }, { ...c, end_line: 2 }, { ...c, end_line: "5" }, { ...c, end_line: 5.5 }, { ...c, end_line: null }]));
  assert.deepEqual(kept.map((x) => x.end_line), [undefined, 5, 3, null], "an end before the start, or not a whole number, leaves the comment out");
});

test("a queue keeps the pull each comment was written on, and one with none (before card 319) or a wrong one is on the default read", () => {
  const c = { path: "a.py", line: 3, side: "new", text: "x" };
  const kept = cardReviewQueue(JSON.stringify([{ ...c, pull: 7 }, c, { ...c, pull: -1 }, { ...c, pull: "7" }, { ...c, pull: 1.5 }, { ...c, pull: null }]));
  assert.deepEqual(kept.map((x) => x.pull), [7, 0, 0, 0, 0, 0]);
});
