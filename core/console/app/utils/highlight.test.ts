import { test } from "node:test";
import assert from "node:assert/strict";
import { highlight } from "./highlight.ts";

const bare = (lines: string[]) => lines.map((l) => (l ? [{ text: l }] : []));

test("a language is found by its name, its alias or the extension of a path, whatever the case", () => {
  for (const name of ["py", "Python", "x.PY", "a/b.pyi", "core/x.py"]) assert.equal(highlight(["def f(): pass"], name)[0]?.some((t) => t.kind === "keyword"), true, name);
});

test("TypeScript, JavaScript and HTML are found by name, alias or extension, and a Vue file is still raw", () => {
  for (const name of ["ts", "TypeScript", "x.test.ts", "x.mjs"]) assert.equal(highlight(["const a = 1"], name)[0]?.[0]?.kind, "keyword", name);
  for (const name of ["html", "page.html"]) assert.equal(highlight(["<b>"], name)[0]?.[1]?.kind, "tag", name);
  assert.deepEqual(highlight(["const a = 1"], "x.vue"), bare(["const a = 1"]));
});

test("a language it does not know gives each line back whole and uncoloured, an empty line as no token", () => {
  for (const name of ["rust", "", "Makefile", "a.b/Makefile"]) assert.deepEqual(highlight(["def f()", "", "  x"], name), bare(["def f()", "", "  x"]), name);
});

test("it answers one row of tokens per line", () => {
  assert.equal(highlight(["a", "", "b", ""], "py").length, 4);
  assert.deepEqual(highlight([], "py"), []);
});

test("a line of more than 2000 characters stays raw and the state goes over it", () => {
  const long = "x".repeat(100_000);
  assert.deepEqual(highlight([long], "py"), [[{ text: long }]]);
  const rows = highlight(['"""open', long, "close\"\"\" x"], "py");
  assert.deepEqual(rows[1], [{ text: long }]);
  assert.equal(rows[2]?.[0]?.kind, "string");
});

test("the shell's interface is the one function: every other name widens the shell by decision", async () => {
  assert.deepEqual(Object.keys(await import("./highlight.ts")), ["highlight"]);
});
