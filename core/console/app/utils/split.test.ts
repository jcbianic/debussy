import { test } from "node:test";
import assert from "node:assert/strict";
import { splitRows, subCardKind, type CardSplit } from "./split.ts";

const ORDER = ["a", "b", "c", "d"];
const split = (parent: number, columns: string[]): CardSplit => ({ parent, title: `Mère ${parent}`, cards: [], done: 0, total: 0, waiting: 0, columns });

test("a split takes the first row, over the columns from its first to its last", () => {
  assert.deepEqual(splitRows([split(1, ["b", "c"])], ORDER).map(({ split: s, ...r }) => ({ parent: s.parent, ...r })), [{ parent: 1, row: 0, from: 1, to: 2, tone: "family" }]);
});

test("splits that share no column share a row; those whose columns overlap take different rows", () => {
  const rows = splitRows([split(1, ["a", "b"]), split(2, ["c", "d"]), split(3, ["b", "c"])], ORDER);
  const rowOf = (parent: number) => rows.find((r) => r.split.parent === parent)!.row;
  assert.equal(rowOf(1), rowOf(2));
  assert.notEqual(rowOf(3), rowOf(1));
  assert.equal(rows.length, 3);
});

test("a split that skips a column still spans it: another split inside its span takes another row", () => {
  const rows = splitRows([split(1, ["a", "c"]), split(2, ["b"])], ORDER);
  assert.notEqual(rows[0]!.row, rows[1]!.row);
});

test("the widest split is on top, then the one that starts first, then the lower number", () => {
  const rows = splitRows([split(5, ["b"]), split(4, ["a"]), split(3, ["a", "b", "c"])], ORDER);
  assert.deepEqual(rows.map((r) => [r.split.parent, r.row]), [[3, 0], [4, 1], [5, 1]]);
});

test("the colour follows the parity of the row: the first colour on even rows, the second on odd rows", () => {
  const rows = splitRows([split(1, ["a", "b", "c"]), split(2, ["a"]), split(3, ["b"])], ORDER);
  assert.deepEqual(rows.map((r) => [r.row, r.tone]), [[0, "family"], [1, "family-2"], [1, "family-2"]]);
  const three = splitRows([split(1, ["a", "b", "c"]), split(2, ["a", "b"]), split(3, ["a"])], ORDER);
  assert.deepEqual(three.map((r) => r.tone), ["family", "family-2", "family"]);
});

test("a column the order does not know leaves a split out: nothing to span", () => {
  assert.deepEqual(splitRows([split(1, ["zz"]), split(2, [])], ORDER), []);
});

test("a sub-card's box: green at success, grey at failure, in the Director's colour when it waits for the Director, red when it failed, neutral otherwise", () => {
  const sub = (outcome: string, word: string) => ({ id: 1, title: "", state: "", column: "", outcome, word }) as CardSplit["cards"][number];
  assert.equal(subCardKind(sub("success", "done")), "done");
  assert.equal(subCardKind(sub("failure", "done")), "closed");
  assert.equal(subCardKind(sub("", "asks")), "you");
  assert.equal(subCardKind(sub("", "awaits")), "you");
  assert.equal(subCardKind(sub("", "failed")), "bad");
  assert.equal(subCardKind(sub("", "running")), "rest");
  assert.equal(subCardKind(sub("", "unstarted")), "rest");
});
