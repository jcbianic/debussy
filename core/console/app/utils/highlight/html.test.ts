import { test } from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { highlight } from "../highlight.ts";

/** The tokens of lines, as [text, kind] pairs of those that have a kind; and the lines back, which must be exact. */
function read(lines: string[], of = "html") {
  const rows = highlight(lines, of);
  rows.forEach((row, i) => assert.equal(row.map((t) => t.text).join(""), lines[i], `line ${i} comes back exactly`));
  assert.ok(rows.every((row) => row.every((t) => t.text !== "")), "no empty token");
  return rows.map((row) => row.filter((t) => t.kind).map((t) => [t.text, t.kind]));
}

test("a tag's name, its attributes and their values, quoted either way or not at all", () => {
  assert.deepEqual(read([`<a href="x" data-y='z' disabled>`])[0], [["a", "tag"], ["href", "attr"], ['"x"', "string"], ["data-y", "attr"], ["'z'", "string"], ["disabled", "attr"]]);
  assert.deepEqual(read(["<p class=big>text</p>"])[0], [["p", "tag"], ["class", "attr"], ["big", "string"], ["p", "tag"]]);
  assert.deepEqual(read(["<br/>"])[0], [["br", "tag"]]);
});

test("a language is found by its name or its extension", () => {
  for (const name of ["html", "HTML", "page.html", "a/b.htm"]) assert.equal(read(["<b>"], name)[0]?.[0]?.[1], "tag", name);
});

test("a tag opened over three lines carries its state, and so does a quote left open", () => {
  const [a, b, c] = read(["<input", '  type="text"', ">"]);
  assert.deepEqual(a, [["input", "tag"]]);
  assert.deepEqual(b, [["type", "attr"], ['"text"', "string"]]);
  assert.deepEqual(c, []);
  const [d, e, f] = read(['<a title="one', 'two" href=x>', "text"]);
  assert.deepEqual(d, [["a", "tag"], ["title", "attr"], ['"one', "string"]]);
  assert.deepEqual(e, [['two"', "string"], ["href", "attr"], ["x", "string"]]);
  assert.deepEqual(f, []);
});

test("a comment over two lines hands the markup back", () => {
  const [a, b] = read(["<!-- a", "b --><i>"]);
  assert.deepEqual(a, [["<!-- a", "comment"]]);
  assert.deepEqual(b, [["b -->", "comment"], ["i", "tag"]]);
  assert.deepEqual(read(["x <!-- c --> y"])[0], [["<!-- c -->", "comment"]]);
});

test("a doctype is a keyword", () => {
  assert.deepEqual(read(["<!DOCTYPE html>"])[0], [["<!DOCTYPE html>", "keyword"]]);
});

test("an entity stays bare", () => {
  assert.deepEqual(read(["a &amp; b &lt;"])[0], []);
});

test("a script's content is TypeScript's, on one line and over several", () => {
  assert.deepEqual(read(["<script>const a = `${b}`;</script>"])[0], [["script", "tag"], ["const", "keyword"], ["`", "string"], ["}`", "string"], ["script", "tag"]]);
  const [a, b, c, d] = read(['<script type="module">', "  const x = `a", "b ${1}`;", "</script><p>"]);
  assert.deepEqual(a, [["script", "tag"], ["type", "attr"], ['"module"', "string"]]);
  assert.deepEqual(b, [["const", "keyword"], ["`a", "string"]]);
  assert.deepEqual(c, [["b ", "string"], ["1", "number"], ["}`", "string"]]);
  assert.deepEqual(d, [["script", "tag"], ["p", "tag"]]);
});

test("a style's content stays bare, and the markup after it is back", () => {
  assert.deepEqual(read(["<style>p { color: red }</style>"])[0], [["style", "tag"], ["style", "tag"]]);
  const [a, b, c] = read(["<style>", "a { content: 'x' } /* c */", "</style><b>"]);
  assert.deepEqual([a, b, c], [[["style", "tag"]], [], [["style", "tag"], ["b", "tag"]]]);
});

test("a script's TypeScript starts afresh after its closing tag", () => {
  const rows = read(["<script>/* open", "</script>", "const a", "<script>", "const b"]);
  assert.deepEqual(rows[2], []);
  assert.deepEqual(rows[4], [["const", "keyword"]]);
});

test("the site's own pages come back exactly", () => {
  const dir = new URL("../../../../../site/src/", import.meta.url);
  const files = readdirSync(dir).filter((f) => f.endsWith(".html"));
  assert.ok(files.length > 3, "the corpus is there");
  for (const f of files) read(readFileSync(new URL(f, dir), "utf8").split("\n"));
});

test("2000 lines of noise come back exactly", () => {
  let seed = 13;
  const next = () => (seed = (seed * 1103515245 + 12345) % 2 ** 31) / 2 ** 31;
  const alphabet = `<>/!-="' abcscriptstyle&;\`\${}`;
  const lines = Array.from({ length: 2000 }, () => Array.from({ length: Math.floor(next() * 40) }, () => alphabet[Math.floor(next() * alphabet.length)]).join(""));
  read(lines);
});
