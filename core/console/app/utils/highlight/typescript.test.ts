import { test } from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { highlight } from "../highlight.ts";

/** The tokens of lines, as [text, kind] pairs of those that have a kind; and the lines back, which must be exact. */
function read(lines: string[], of = "ts") {
  const rows = highlight(lines, of);
  rows.forEach((row, i) => assert.equal(row.map((t) => t.text).join(""), lines[i], `line ${i} comes back exactly`));
  assert.ok(rows.every((row) => row.every((t) => t.text !== "")), "no empty token");
  return rows.map((row) => row.filter((t) => t.kind).map((t) => [t.text, t.kind]));
}

test("keywords, the name after class, interface, type, function and enum, constants and numbers", () => {
  assert.deepEqual(read(["export function f(x: number) { return null }"])[0], [["export", "keyword"], ["function", "keyword"], ["f", "name"], ["return", "keyword"], ["null", "number"]]);
  assert.deepEqual(read(["interface A extends B {}"])[0], [["interface", "keyword"], ["A", "name"], ["extends", "keyword"]]);
  assert.deepEqual(read(["const n = 1_000n + 0b1010 + 0x1F + 1.5e-3 + true"])[0], [["const", "keyword"], ["1_000n", "number"], ["0b1010", "number"], ["0x1F", "number"], ["1.5e-3", "number"], ["true", "number"]]);
  assert.deepEqual(read(["item2 = x1"])[0], []);
});

test("every spelling of JavaScript and TypeScript resolves to the one lexer", () => {
  for (const name of ["ts", "typescript", "js", "JavaScript", "x.test.ts", "x.mts", "x.cts", "x.js", "x.mjs", "x.cjs"]) assert.equal(read(["const a"], name)[0]?.[0]?.[1], "keyword", name);
  for (const name of ["x.tsx", "x.jsx", "x.vue"]) assert.deepEqual(read(["const a"], name)[0], [], name);
});

test("both quotes, each holding the other", () => {
  assert.deepEqual(read([`"it's" + 'say "hi"' + 1`])[0], [[`"it's"`, "string"], [`'say "hi"'`, "string"], ["1", "number"]]);
  assert.deepEqual(read([`x = "a \\" // b" // c`])[0], [[`"a \\" // b"`, "string"], ["// c", "comment"]]);
  assert.deepEqual(read([`x = "open`, "y = 2"]).map((r) => r.length), [1, 1]);
});

test("a line comment, and a block comment carried over lines that hands the code back", () => {
  assert.deepEqual(read(["x = y / 2 // half"])[0], [["2", "number"], ["// half", "comment"]]);
  const [a, b] = read(["/* a", "b */ const"]);
  assert.deepEqual(a, [["/* a", "comment"]]);
  assert.deepEqual(b, [["b */", "comment"], ["const", "keyword"]]);
  assert.deepEqual(read(["/* a */ 1 /* b */"])[0], [["/* a */", "comment"], ["1", "number"], ["/* b */", "comment"]]);
});

test("a slash opens a regex where a value is expected, and divides after a value", () => {
  assert.deepEqual(read(["/[/]+/g.test(x)"])[0], [["/[/]+/g", "string"]]);
  assert.deepEqual(read(["a / b / c"])[0], []);
  assert.deepEqual(read(["f(1) / 2 / 3"])[0], [["1", "number"], ["2", "number"], ["3", "number"]]);
  assert.deepEqual(read(["x = a[0] / 2"])[0], [["0", "number"], ["2", "number"]]);
  assert.deepEqual(read(["return /a\\/b/i.test(s)"])[0], [["return", "keyword"], ["/a\\/b/i", "string"]]);
  assert.deepEqual(read(["if (x) y = cond ? /a/ : 1"])[0], [["if", "keyword"], ["/a/", "string"], ["1", "number"]]);
  assert.deepEqual(read(["a = /unclosed", "b = 1"]).map((r) => r.length), [0, 1]);
});

test("a template is code inside its braces, text outside, nested as deep as written", () => {
  assert.deepEqual(read(["`a ${b ? `c` : \"d\"} e`"])[0], [["`a ", "string"], ["`c`", "string"], ['"d"} e`', "string"]]);
  assert.deepEqual(read(["`n: ${1 + 2}`"])[0], [["`n: ", "string"], ["1", "number"], ["2", "number"], ["}`", "string"]]);
});

test("a template over three lines, with code in the middle one", () => {
  const [a, b, c] = read(["x = `one", "${ const } two", "three` + 1"]);
  assert.deepEqual(a, [["`one", "string"]]);
  assert.deepEqual(b, [["const", "keyword"], ["} two", "string"]]);
  assert.deepEqual(c, [["three`", "string"], ["1", "number"]]);
});

test("a braces pair in code does not close the template's hole early", () => {
  assert.deepEqual(read(["`${ {a: 1}.a } z`"])[0], [["`", "string"], ["1", "number"], ["} z`", "string"]]);
});

test("a template nested deeper than the stack stays exact", () => {
  const deep = "`${".repeat(20) + "x" + "}`".repeat(20);
  read([deep]);
});

test("the shell's own files come back exactly", () => {
  const dir = new URL("../", import.meta.url);
  const files = readdirSync(dir).filter((f) => f.endsWith(".ts"));
  assert.ok(files.length > 5, "the corpus is there");
  for (const f of files) read(readFileSync(new URL(f, dir), "utf8").split("\n"));
});

test("2000 lines of noise come back exactly", () => {
  let seed = 11;
  const next = () => (seed = (seed * 1103515245 + 12345) % 2 ** 31) / 2 ** 31;
  const alphabet = "`'\"/\\${}()<>* abcdefxyz_0129.";
  const lines = Array.from({ length: 2000 }, () => Array.from({ length: Math.floor(next() * 40) }, () => alphabet[Math.floor(next() * alphabet.length)]).join(""));
  read(lines);
});
