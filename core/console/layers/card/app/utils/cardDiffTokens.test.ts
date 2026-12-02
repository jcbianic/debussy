import { test } from "node:test";
import assert from "node:assert/strict";
import { cardDiffTokens } from "./cardDiffTokens.ts";
import type { CardChange } from "./cards.ts";

type Row = CardChange["rows"][number];
const row = (kind: Row["kind"], text: string): Row => ({ kind, text, old: null, new: null }) as Row;
const kinds = (tokens: { text: string; kind?: string }[]) => tokens.filter((t) => t.kind).map((t) => `${t.kind}:${t.text}`);
const joined = (tokens: { text: string }[]) => tokens.map((t) => t.text).join("");

test("each row gives back exactly its text, tokens end to end", () => {
  const rows = [row("hunk", "@@ -1,2 +1,2 @@ def f"), row("ctx", "def f(x):"), row("del", "    return 'a'  # old"), row("add", "    return \"b\"  # new")];
  const out = cardDiffTokens(rows, "core/x.py");
  assert.equal(out.length, rows.length);
  rows.forEach((r, i) => assert.equal(joined(out[i]!), r.text));
  assert.deepEqual(kinds(out[1]!), ["keyword:def", "name:f"]);
  assert.ok(kinds(out[3]!).includes("comment:# new"));
});

test("a docstring opened in the context and closed in an added row colours the added row as a string", () => {
  const out = cardDiffTokens([row("ctx", 'x = """'), row("add", 'still text"""  # c')], "x.py");
  assert.deepEqual(kinds(out[1]!), ['string:still text"""', "comment:# c"]);
});

test("a docstring opened by a removed row does not colour the added rows after it: the sides are apart", () => {
  const out = cardDiffTokens([row("del", 'x = """'), row("add", "y = 1")], "x.py");
  assert.deepEqual(kinds(out[1]!), ["number:1"]);
  assert.deepEqual(kinds(out[0]!), ['string:"""']);
});

test("a docstring left open at the end of a hunk does not run into the next", () => {
  const out = cardDiffTokens([row("hunk", "@@ -1 +1 @@"), row("add", 'x = """'), row("hunk", "@@ -9 +9 @@"), row("add", "y = 1")], "x.py");
  assert.deepEqual(kinds(out[3]!), ["number:1"]);
});

test("the head of a hunk is one raw token, and an unknown path gives raw rows", () => {
  const out = cardDiffTokens([row("hunk", "@@ -1 +1 @@ def f"), row("add", "def g(): pass")], "Makefile");
  assert.deepEqual(out[0], [{ text: "@@ -1 +1 @@ def f" }]);
  assert.deepEqual(out[1], [{ text: "def g(): pass" }]);
  assert.deepEqual(cardDiffTokens([row("hunk", "@@ -1 +1 @@ x")], "x.py")[0], [{ text: "@@ -1 +1 @@ x" }]);
});
