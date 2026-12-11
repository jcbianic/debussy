// A layer declares what the others may take from it: layers/<layer>/interface.json, the sorted names (utils, composables, components) that at
// least one other layer uses. The lint refuses any other name of another layer (`debussy/layer-calls`); this proves the declarations are true.
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { ESLint } from "eslint";
import { BRICKS, ROOT } from "./debussy.mjs";
import { declaredInterface, owners, shellInterface } from "./nuxt-maps.mjs";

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
const PINNED = { account: 1, agent: 1, board: 2, card: 5, host: 0, instance: 0, plan: 0, queue: 0, session: 16 };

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

// The shell's part offered to the extensions' console layers (ADR 0104 D1, card 446): app/interface.json, in the form of a layer's. Its names are
// pinned (a name added, dropped or renamed is an amendment of the ADR and a release note); `test/nuxt/shell-interface.contract.ts` pins their types.
const OFFERED = ["AppPage", "BaseComposer", "BaseFold", "extensionCommands", "extensionNav", "onConsoleEvent", "provideExtensionActs", "provideOverlay", "tk",
  "useAct", "useActiveField", "useCommands", "useFormat", "useGateway", "useNow", "usePolledRead", "writeField"];
const CONFIG_KEYS = ["extensionCommands", "extensionNav"];   // the app.config keys a layer fills: no auto-import, so no entry in Nuxt's maps

test("446:C4 the shell's part offered to extensions is pinned, sorted and without duplicates", () => {
  assert.deepEqual(shellInterface(), OFFERED);
});

test("446:C4 every name the shell offers is the shell's according to Nuxt's maps, and every key is declared in its app.config", () => {
  const { values, components } = owners();
  const config = readFileSync(resolve(ROOT, "app/app.config.ts"), "utf8");
  for (const name of shellInterface()) {
    if (CONFIG_KEYS.includes(name)) assert.match(config, new RegExp(`^  ${name}:`, "m"), `${name} in app/app.config.ts`);
    else assert.equal(values.get(name) ?? components.get(name), "shell", name);
  }
});
