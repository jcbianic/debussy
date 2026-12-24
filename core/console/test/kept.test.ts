import { test, type TestContext } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { keeper } from "./kept.mjs";

/* The runs of a test, which take a component made of its text, of the tools and of `types`. */
function runs(t: TestContext) {
  const home = mkdtempSync(join(tmpdir(), "debussy-kept-")), types = join(home, "types.ts"), dir = join(home, "kept"), made: string[] = [];
  t.after(() => rmSync(home, { recursive: true }));
  writeFileSync(types, "one");
  const kept = (tools = "vue 3") => keeper(dir, tools);
  const run = ({ raw = "card", tools = "vue 3", meanwhile = () => {} } = {}) => {
    const { read, keep } = kept(tools);
    return keep("Card.vue", raw, () => { const text = `${raw}, ${tools}, ${read(types)}`; made.push(text); meanwhile(); return text; });
  };
  return { run, made, types, kept, entries: () => readdirSync(dir).map((entry) => join(dir, entry)) };
}

test("what a run made is given to the next, from one entry", (t) => {
  const { run, made, entries } = runs(t);
  assert.deepEqual([run(), run()], ["card, vue 3, one", "card, vue 3, one"]);
  assert.deepEqual([made.length, entries().length], [1, 1]);
});

test("once its text, the tools or a file read on the way changed, it is made again, then given", (t) => {
  const { run, made, types } = runs(t);
  run();
  assert.deepEqual([run({ raw: "tile" }), run({ raw: "tile" })], ["tile, vue 3, one", "tile, vue 3, one"]);
  const now = { raw: "tile", tools: "vue 4" };
  assert.deepEqual([run(now), run(now)], ["tile, vue 4, one", "tile, vue 4, one"]);
  writeFileSync(types, "two");
  assert.deepEqual([run(now), run(now)], ["tile, vue 4, two", "tile, vue 4, two"]);
  assert.equal(made.length, 4);
});

test("a file written while something is made of it does not pass for the one it was made of", (t) => {
  const { run, types } = runs(t);
  assert.equal(run({ meanwhile: () => writeFileSync(types, "two") }), "card, vue 3, one");
  assert.equal(run(), "card, vue 3, two");
});

test("a file read for one is held by the next, whose maker took it from its memory, as Vue's compiler does", (t) => {
  const { types, kept } = runs(t);
  const run = () => {
    const { read, keep } = kept();
    let memory: string | undefined;
    return ["Card.vue", "Tile.vue"].map((name) => keep(name, name, () => `${name}, ${memory ??= read(types)}`));
  };
  assert.deepEqual([run(), run()], [["Card.vue, one", "Tile.vue, one"], ["Card.vue, one", "Tile.vue, one"]]);
  writeFileSync(types, "two");
  assert.deepEqual(run(), ["Card.vue, two", "Tile.vue, two"]);
});

test("an entry cut short, or made of a file that is gone, is made again", (t) => {
  const { run, made, types, entries } = runs(t);
  run();
  for (const entry of entries()) writeFileSync(entry, "{\"known\":");
  assert.equal(run(), "card, vue 3, one");
  assert.equal(made.length, 2);
  rmSync(types);
  assert.throws(() => run(), { code: "ENOENT", path: types }, "it is read anew, to be made");
});
