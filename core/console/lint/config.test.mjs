// What eslint.config.mjs leaves out of a file's configuration, and what holds it there instead.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { ESLint } from "eslint";
import { BRICKS, ROOT } from "./debussy.mjs";
import { declaredInterface, owners, shellInterface } from "./nuxt-maps.mjs";

const eslint = new ESLint({ cwd: ROOT });
const configured = (file) => eslint.calculateConfigForFile(join(ROOT, file));

test("a layer's file is configured with what `layer-calls` reads elsewhere, so that ESLint keeps no result past a change of it", async () => {
  const watched = async (file) => (await configured(file)).settings.debussyNames;
  const [names, interfaces] = await watched("layers/card/app/pages/x.vue");
  for (const layer of BRICKS) for (const name of declaredInterface(layer)) assert.ok(names.some(([said, owner]) => said === name && owner === layer), `${name}: the interface lists it, so another layer says it`);
  assert.deepEqual(interfaces, BRICKS.map((layer) => [layer, declaredInterface(layer)]));
  assert.ok(names.length < owners().values.size / 4, "a name that its own layer alone says is not watched");
  assert.deepEqual(await watched("e2e/probe/x/console/app/pages/x.vue"), [[...owners().values, ...owners().components], BRICKS, shellInterface()]);
  assert.equal(await watched("app/pages/x.vue"), undefined);
});

test("Nuxt's names are no globals where the type check reads, which refuses to assign them, nor in a node script, which has none of them", async () => {
  const { include } = JSON.parse(readFileSync(join(ROOT, ".nuxt/tsconfig.json"), "utf8"));
  for (const folder of ["app", "layers/*/app"]) assert.ok(include.includes(`../${folder}/**/*`), folder);
  const knows = async (file) => { const { globals } = (await configured(file)).languageOptions; return ["nextTick", "useGateway"].map((name) => name in globals); };
  for (const file of ["app/utils/x.ts", "layers/card/app/pages/x.vue"]) assert.deepEqual(await knows(file), [true, false], file);
  for (const file of ["server/middleware/x.ts", "e2e/probe/x/console/app/pages/x.vue"]) assert.deepEqual(await knows(file), [true, true], file);
  assert.deepEqual(await knows("scripts/x.mjs"), [false, false]);
});
