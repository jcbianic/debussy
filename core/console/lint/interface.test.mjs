// interface.json lists what at least one other layer uses; `debussy/layer-calls` refuses the rest, and this proves the lists true.
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, globSync, readFileSync, writeFileSync } from "node:fs";
import { resolve, sep } from "node:path";
import { ESLint, Linter } from "eslint";
import { BRICKS, ROOT, eager, pascal, plugin } from "./debussy.mjs";
import { declaredInterface, owners, shellInterface } from "./nuxt-maps.mjs";

/* `UPDATE_INTERFACES=1 node --test lint/interface.test.mjs` writes the measured uses into the interface.json files (then pin the counts below).
   The rule runs alone, with the parsers of the console's configuration, on the files that say a name of another layer not found used yet: no other can add one. */
async function crossUses() {
  const { values, components } = owners();
  const { languageOptions: { parser, parserOptions } } = await new ESLint({ cwd: ROOT }).calculateConfigForFile("layers/board/any.vue");
  const interfaces = Object.fromEntries(BRICKS.map((b) => [b, []]));
  const config = [{ files: ["**/*.{ts,vue}"], languageOptions: { parser, parserOptions }, plugins: { debussy: plugin }, rules: { "debussy/layer-calls": ["error", { interfaces }] } }];
  const linter = new Linter({ cwd: ROOT });
  const drawn = (tag) => (components.has(pascal(tag)) ? pascal(tag) : eager(pascal(tag)));
  const uses = new Map(BRICKS.map((b) => [b, new Set()]));
  for (const file of globSync("layers/**/*.{ts,vue}", { cwd: ROOT }).sort()) {
    const filename = resolve(ROOT, file), text = readFileSync(filename, "utf8"), mine = file.split(sep)[1];
    const open = (name, to) => to !== mine && uses.has(to) && !uses.get(to).has(name);
    if (!text.match(/[\w$]+/g)?.some((name) => open(name, values.get(name))) && !text.match(/(?<=<)[\w-]+/g)?.some((tag) => open(drawn(tag), components.get(drawn(tag))))) continue;
    for (const { message, fatal } of linter.verify(text, config, { filename })) {
      assert.ok(!fatal, `${file}: ${message}`);
      const [, name, to] = /« <?([\w$]+)>? » is the layer « (\w+) »'s and/.exec(message) ?? [];
      if (to) uses.get(to).add(components.has(eager(name)) ? eager(name) : name);
    }
  }
  return uses;
}

/* A name leaves when its last outside user does, and the count drops here: it only shrinks. Raise one only in a commit that says why. */
const PINNED = { account: 1, agent: 1, board: 4, card: 8, host: 0, instance: 0, plan: 1, queue: 0, session: 16 };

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
  if (process.env.UPDATE_INTERFACES) for (const layer of BRICKS) writeFileSync(resolve(ROOT, "layers", layer, "interface.json"), `${JSON.stringify([...uses.get(layer)].sort(), null, 2)}\n`);
  for (const layer of BRICKS) assert.deepEqual(declaredInterface(layer), [...uses.get(layer)].sort(), layer);
});

// app/interface.json, the shell's part offered to the extensions' console layers (ADR 0104 D1): a name added, dropped or renamed amends the ADR and
// needs a release note; `test/nuxt/shell-interface.contract.ts` pins their types.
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
