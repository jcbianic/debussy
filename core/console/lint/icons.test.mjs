// Every `i-lucide-*` name the console's sources write is in the collection it ships: Nuxt Icon draws an unknown one blank, and nothing else says so.
// The names a board's file may give (`i-lucide-${board.icon}`) are the domain's closed list (`debussy.board.ICONS`), read here as the gateway serves it.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { sources } from "./catalogues.mjs";

const lucide = createRequire(import.meta.url)("@iconify-json/lucide/icons.json");
const shipped = new Set([...Object.keys(lucide.icons), ...Object.keys(lucide.aliases)]);

/* A name composed after its first letters (`i-lucide-arrow-${way}`) is read as `arrow-`, so it is reported too: nobody could check it. */
const unknown = (files) => files.flatMap(({ file, text }) =>
  [...text.matchAll(/\bi-lucide-([a-z0-9-]+)/g)].filter(([, name]) => !shipped.has(name)).map(([said]) => `${file}: « ${said} » is no icon of @iconify-json/lucide, so it draws nothing`));

test("every Lucide icon the console, its layers, the extensions and the probe name is one the console ships", () => {
  const files = sources();
  assert.ok(files.some(({ text }) => text.includes("i-lucide-")), "the sources are read");
  assert.deepEqual(unknown(files), []);
});

test("every icon a board may take is one the console ships", () => {
  const types = readFileSync(new URL("../app/utils/gateway.gen.ts", import.meta.url), "utf8"); // generated from the domain's code by `pnpm gen:gateway`, before the tests
  const offered = [...(types.match(/\* Icons\n\s*\* @default \[([^\]]*)\]/)?.[1] ?? "").matchAll(/"([^"]+)"/g)].map(([, name]) => name);
  assert.ok(offered.includes("kanban"), "the list is read: a board's default icon is in it");
  assert.deepEqual(offered.filter((name) => !(name in lucide.icons)), []);
});

test("an unknown name is reported with its file, in a template and in a script; an icon, an alias and a board's own icon pass", () => {
  const found = unknown([
    { file: "a.vue", text: `<UIcon name="i-lucide-send" /><UIcon name="i-lucide-send-off" />` },
    { file: "b.ts", text: "const a = { icon: 'i-lucide-circle-help' }; const b = `i-lucide-${board.icon}`; const c = `i-lucide-arrow-${way}`;" },
  ]);
  assert.deepEqual(found.map((f) => f.replace(/ is no icon.*/, "")), ["a.vue: « i-lucide-send-off »", "b.ts: « i-lucide-arrow- »"]);
});
