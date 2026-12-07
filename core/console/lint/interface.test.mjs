// A layer declares what the others may take from it: layers/<layer>/interface.json, the sorted names (utils, composables, components) that at
// least one other layer uses. The lint refuses any other name of another layer (`debussy/layer-calls`); this proves the declarations are true.
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { ESLint } from "eslint";
import { BRICKS, ROOT } from "./debussy.mjs";
import { declaredInterface, owners } from "./nuxt-maps.mjs";

/** What each layer takes from the others, measured by the rule itself on every file of layers/, with every interface empty: `Map<layer, Set<name>>`.
 * `UPDATE_INTERFACES=1 node --test lint/interface.test.mjs` writes the result into the interface.json files (then pin the counts below). */
async function crossUses() {
  const eslint = new ESLint({ cwd: ROOT, ruleFilter: ({ ruleId }) => ruleId === "debussy/layer-calls",
    overrideConfig: [{ files: ["layers/**/*.{ts,vue}"], rules: { "debussy/layer-calls": ["error", { interfaces: Object.fromEntries(BRICKS.map((b) => [b, []])) }] } }] });
  const uses = new Map();
  for (const { messages } of await eslint.lintFiles(["layers/**/*.{ts,vue}"])) {
    for (const { message } of messages) {
      const [, name, to] = /« <?([\w$]+)>? » is the layer « (\w+) »'s and/.exec(message) ?? [];
      if (to) uses.set(to, (uses.get(to) ?? new Set()).add(name.replace(/^Lazy(?=[A-Z])/, (l) => (owners().components.has(name) ? "" : l))));
    }
  }
  return uses;
}

/** The size of each layer's interface. A name leaves when its last outside user does, and the count drops here: it only ever shrinks.
 * Raise one only in a commit that says why the layer must offer more. */
const PINNED = { account: 1, agent: 1, board: 2, card: 5, host: 0, instance: 0, plan: 0, queue: 0, session: 15 };

test("every layer declares its interface, and the pinned counts are the layers' own", () => {
  for (const layer of BRICKS) assert.ok(existsSync(resolve(ROOT, "layers", layer, "interface.json")), `layers/${layer}/interface.json is missing`);
  assert.deepEqual(Object.keys(PINNED).sort(), [...BRICKS].sort());
  for (const layer of BRICKS) assert.ok(Array.isArray(declaredInterface(layer)) && declaredInterface(layer).length === PINNED[layer], `${layer}: ${declaredInterface(layer).length}`);
});

test("an interface is sorted and without duplicates", () => {
  for (const layer of BRICKS) {
    const names = declaredInterface(layer);
    assert.deepEqual(names, [...new Set(names)].sort(), layer);
  }
});

test("every name an interface lists is its layer's, according to Nuxt's maps", () => {
  const { values, components } = owners();
  for (const layer of BRICKS) for (const name of declaredInterface(layer)) assert.equal(values.get(name) ?? components.get(name), layer, `${layer}: ${name}`);
});

test("every name an interface lists has a user in another layer: a name nobody takes leaves", async () => {
  const uses = await crossUses();
  if (process.env.UPDATE_INTERFACES) for (const layer of BRICKS) writeFileSync(resolve(ROOT, "layers", layer, "interface.json"), `${JSON.stringify([...(uses.get(layer) ?? [])].sort(), null, 2)}\n`);
  for (const layer of BRICKS) assert.deepEqual(declaredInterface(layer), [...(uses.get(layer) ?? [])].sort(), layer);
});
