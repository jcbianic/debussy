import { test } from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { highlight } from "../highlight.ts";

/** The tokens of lines, as [text, kind] pairs of those that have a kind; and the lines back, which must be exact. */
function read(lines: string[]) {
  const rows = highlight(lines, "py");
  rows.forEach((row, i) => assert.equal(row.map((t) => t.text).join(""), lines[i], `line ${i} comes back exactly`));
  assert.ok(rows.every((row) => row.every((t) => t.text !== "")), "no empty token");
  return rows.map((row) => row.filter((t) => t.kind).map((t) => [t.text, t.kind]));
}

test("keywords, names after def and class, decorators, constants and numbers", () => {
  assert.deepEqual(read(["def f(x): return None"])[0], [["def", "keyword"], ["f", "name"], ["return", "keyword"], ["None", "number"]]);
  assert.deepEqual(read(["class A(B):"])[0], [["class", "keyword"], ["A", "name"]]);
  assert.deepEqual(read(["@app.route(1)"])[0], [["@app.route", "name"], ["1", "number"]]);
  assert.deepEqual(read(["x = 30_000 + 0x1F + 1e-3 + True"])[0], [["30_000", "number"], ["0x1F", "number"], ["1e-3", "number"], ["True", "number"]]);
  assert.deepEqual(read(["item2 = x1"])[0], []);
});

test("a docstring over three lines: the middle is all string, the end gives the code back", () => {
  const [a, b, c] = read(['"""one', "def not_code # nor comment", '"""  x = 1']);
  assert.deepEqual(a, [['"""one', "string"]]);
  assert.deepEqual(b, [["def not_code # nor comment", "string"]]);
  assert.deepEqual(c, [['"""', "string"], ["1", "number"]]);
});

test("a one-line triple string closes on its line", () => {
  assert.deepEqual(read(['x = """a""" # c'])[0], [['"""a"""', "string"], ["# c", "comment"]]);
});

test("a string carries its prefix and its escapes, an f-string is one string", () => {
  assert.deepEqual(read([`f"{a!r:>{w}}" + 1`])[0], [[`f"{a!r:>{w}}"`, "string"], ["1", "number"]]);
  assert.deepEqual(read([`x = "a \\" # b" # c`])[0], [[`"a \\" # b"`, "string"], ["# c", "comment"]]);
  assert.deepEqual(read([`rb'\\x00'`])[0], [[`rb'\\x00'`, "string"]]);
});

test("a string left open ends with its line and carries no state", () => {
  const [a, b] = read(['x = "abc', "y = 2"]);
  assert.deepEqual(a, [['"abc', "string"]]);
  assert.deepEqual(b, [["2", "number"]]);
});

test("a comment after leading tabs is a comment, and the tabs stay", () => {
  assert.deepEqual(read(["\t\t# note"])[0], [["# note", "comment"]]);
  assert.equal(highlight(["\t\tx"], "py")[0]?.map((t) => t.text).join(""), "\t\tx");
});

test("the kernel's own files come back exactly", () => {
  const dir = new URL("../../../../domain/debussy/kernel/", import.meta.url);
  const files = readdirSync(dir).filter((f) => f.endsWith(".py"));
  assert.ok(files.length > 3, "the corpus is there");
  for (const f of files) read(readFileSync(new URL(f, dir), "utf8").split("\n"));
});

test("2000 lines of noise come back exactly", () => {
  let seed = 7;
  const next = () => (seed = (seed * 1103515245 + 12345) % 2 ** 31) / 2 ** 31;
  const alphabet = `"'#\\{}() abcdefxyz_0129.`;
  const lines = Array.from({ length: 2000 }, () => Array.from({ length: Math.floor(next() * 40) }, () => alphabet[Math.floor(next() * alphabet.length)]).join(""));
  read(lines);
});
