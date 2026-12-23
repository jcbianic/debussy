import { test } from "node:test";
import assert from "node:assert/strict";
import { globSync } from "node:fs";
import { ROOT } from "./debussy.mjs";
import { deadExports, consoleSources, UNUSED } from "./exports.mjs";

test("an export with no user is reported, with its file", () => {
  assert.deepEqual(deadExports({ "app/utils/a.ts": "export const unused = 1;\nexport function used() {}\n", "app/utils/b.ts": "const x = used();\n" }), [{ file: "app/utils/a.ts", name: "unused" }]);
});

test("a list of exports names what it exports, and neither its last comma nor a type", () => {
  const list = "const a = 1, b = 2;\ntype T = 1;\nexport {\n  a,\n  b as c,\n  type T,\n};\n";
  assert.deepEqual(deadExports({ "app/utils/a.ts": list }).map(({ name }) => name), ["a", "c"]);
});

test("an export that another file uses passes: in a script, a template, or Nuxt's auto-import (no import)", () => {
  assert.deepEqual(deadExports({
    "layers/card/app/utils/a.ts": "export const one = 1;\nexport const two = 2;\nexport function three() {}\nexport { four };\nconst four = 4;\n",
    "layers/card/app/components/card/X.vue": "<script setup lang=\"ts\">\nconst a = one;\n</script>\n<template><p>{{ two }} {{ three() }} {{ four }}</p></template>\n",
  }), []);
});

test("only a value counts: a type or an interface has no user to find, and a file's own use is no user", () => {
  assert.deepEqual(deadExports({ "app/utils/a.ts": "export type T = string;\nexport interface I { a: string }\nexport const self = 1;\nexport const again = () => self;\n" }),
    [{ file: "app/utils/a.ts", name: "again" }, { file: "app/utils/a.ts", name: "self" }].sort((a, b) => a.name.localeCompare(b.name)));
});

test("a test is no user, and an extension's console layer is", () => {
  assert.deepEqual(deadExports({ "app/utils/a.ts": "export const tested = 1;\n", "app/utils/a.test.ts": "import { tested } from \"./a.ts\";\ntested;\n" }), [{ file: "app/utils/a.ts", name: "tested" }]);
  assert.deepEqual(deadExports({ "app/composables/useField.ts": "export const useField = () => 1;\n", "e2e/probe/debussy_probe/console/app/plugins/probe.ts": "useField();\n" }), []);
});

test("the files outside app/ and a layer's utils and composables are users but export nothing that is held", () => {
  assert.deepEqual(deadExports({ "app/components/base/X.vue": "<script setup lang=\"ts\">\nexport const x = 1;\n</script>", "nuxt.config.ts": "export default {};\n" }), []);
});

test("a path with `/**` in a line comment opens no block comment: the code after it still names its imports", () => {
  assert.deepEqual(deadExports({
    "app/utils/a.ts": "export const used = 1;\n",
    "nuxt.config.ts": "// relays /api/** to the gateway\nimport { used } from \"./app/utils/a\";\nused;\n/* a block */\n",
  }), []);
});

test("a util or a composable is a .ts file: neither this guard nor `layer-calls` reads the exports of another", () => {
  assert.deepEqual(globSync("{app,layers/*/app}/{utils,composables}/**/*.{js,jsx,mjs,cjs,tsx,mts,cts}", { cwd: ROOT }), []);
});

const pinned = (list) => Object.entries(list).flatMap(([file, names]) => Object.keys(names).map((name) => ({ file, name })));

test("the console has no export without a user but those UNUSED pins, and useActiveField, which only the probe uses, passes", () => {
  const sources = consoleSources();
  assert.ok(Object.keys(sources).some((f) => f.startsWith("e2e/probe/") && /useActiveField/.test(sources[f])), "the probe's layer is read");
  const key = ({ file, name }) => `${file}#${name}`;
  const held = new Set(pinned(UNUSED).map(key));
  const dead = deadExports(sources);
  assert.deepEqual(dead.filter((d) => !held.has(key(d))), [], "an export no file uses: take its `export` off, or give it a user");
  const found = new Set(dead.map(key));
  assert.deepEqual([...held].filter((k) => !found.has(k)), [], "a pin that is used now, or gone: take it out of UNUSED (the list only shrinks)");
  assert.ok(!found.has("app/composables/useActiveField.ts#useActiveField"));
});

test("654:C4 the i18n configuration is read: an export it alone names passes, and without it is reported", () => {
  const sources = consoleSources();
  assert.ok("i18n/i18n.config.ts" in sources, "i18n/i18n.config.ts is read");
  const held = { "app/utils/a.ts": "export const rules = 1;\n" };
  assert.deepEqual(deadExports({ ...held, "i18n/i18n.config.ts": "export default { pluralRules: rules };\n" }), []);
  assert.deepEqual(deadExports(held), [{ file: "app/utils/a.ts", name: "rules" }]);
});

test("UNUSED does not grow: 86 names are pinned, and the count falls with each one that goes", () => {
  assert.equal(pinned(UNUSED).length, 86);
});

test("a name said only in a comment has no user, and each pin says why", () => {
  assert.deepEqual(deadExports({ "app/utils/a.ts": "export const a = 1;\nexport const b = 2;", "app/utils/c.ts": "// uses a\n/* and b */\nexport const c = 3;" }).map((d) => d.name), ["a", "b", "c"]);
  assert.deepEqual(deadExports({ "app/utils/a.ts": "export const a = 1;", "app/utils/c.ts": "const u = \"http://x\"; const v = a;" }).map((d) => d.name), ["a"].slice(1));
  for (const [file, names] of Object.entries(UNUSED)) for (const [name, why] of Object.entries(names)) assert.ok(typeof why === "string" && why.length > 8, `${file}#${name} has no reason`);
});
