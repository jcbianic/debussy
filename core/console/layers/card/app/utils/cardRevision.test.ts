import { test } from "node:test";
import assert from "node:assert/strict";
import { cardRevisionFold, cardTokensMarked } from "./cardRevision.ts";

type Row = { kind: "add" | "del" | "ctx"; text: string };
const ctx = (n: number, from = 0): Row[] => Array.from({ length: n }, (_, i) => ({ kind: "ctx", text: `l${from + i}` }));
const OPTS = { context: 3, least: 4 };
const folds = (rows: Row[]) => cardRevisionFold(rows, OPTS).filter((x) => "fold" in x);

test("415:C2 a run of 4 unchanged lines folds, a run of 3 stays", () => {
  const change: Row = { kind: "add", text: "new" };
  // 3 lines of context stay beside the change: a run of 7 hides 4, a run of 6 hides 3
  assert.deepEqual(folds([...ctx(7), change, ...ctx(3)]).map((f) => "count" in f && f.count), [4]);
  assert.deepEqual(folds([...ctx(6), change, ...ctx(3)]), []);
});

test("415:C2 the lines within 3 of a change stay, the rest folds into bands", () => {
  const items = cardRevisionFold([...ctx(8), { kind: "del", text: "x" }, ...ctx(8, 8)], OPTS);
  assert.deepEqual(items.filter((x) => "row" in x).map((x) => ("row" in x ? x.row : -1)), [5, 6, 7, 8, 9, 10, 11]);
  assert.deepEqual(items.filter((x) => "fold" in x).map((f) => ("from" in f ? [f.from, f.to] : [])), [[0, 4], [12, 16]]);
});

test("415:C2 a band says the headings it hides, else the section around it", () => {
  const rows: Row[] = [
    { kind: "ctx", text: "# Titre" }, ...ctx(5), { kind: "ctx", text: "## Plan" }, ...ctx(5, 10), { kind: "add", text: "x" },
  ];
  const [band] = folds(rows);
  assert.ok(band && "title" in band);
  assert.equal(band.title, "Titre · Plan");   // the headings among the hidden lines, in order
  const [inside] = folds([{ kind: "ctx", text: "## Contexte" }, ...ctx(9), { kind: "add", text: "x" }]);
  assert.ok(inside && "title" in inside);
  assert.equal(inside.title, "Contexte");   // the heading is among the hidden lines
  const [around] = folds([{ kind: "ctx", text: "## Contexte" }, { kind: "add", text: "x" }, ...ctx(12), { kind: "add", text: "y" }]);
  assert.ok(around && "title" in around);
  assert.equal(around.title, "Contexte");   // no heading inside: the section that holds it
});

test("415:C2 a text with no change is one band", () => {
  assert.equal(folds(ctx(30)).length, 1);
});

test("415:T4 the tokens cut at the changed words and glued back give the text", () => {
  const tokens = [{ text: "le " }, { text: "chat", kind: "kw" }, { text: " dort" }];
  const cut = cardTokensMarked(tokens, [[3, 7]]);
  assert.deepEqual(cut, [{ text: "le " }, { text: "chat", kind: "kw", changed: true }, { text: " dort" }]);
  assert.equal(cardTokensMarked(tokens, [[1, 5]]).map((t) => t.text).join(""), "le chat dort");
  assert.deepEqual(cardTokensMarked(tokens, [[1, 5]]).filter((t) => t.changed).map((t) => t.text), ["e ", "ch"]);
  assert.deepEqual(cardTokensMarked(tokens, []), tokens);
});
