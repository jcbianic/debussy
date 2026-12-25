import { test } from "node:test";
import assert from "node:assert/strict";
import { RENDER_MARK, RENDER_PAST } from "../utils/polling.ts";

/** What a page asks to read again, before it is there then once it is, and the mark its feed starts from: its server read it at `mark` ("" for none), `past` on answers of a moment ago. */
async function loaded(mark: string | null, past: string[] = []) {
  const again: string[][] = [], seeds: string[] = [], there: (() => void)[] = [];
  const nuxt = {
    defineNuxtPlugin: (setup: unknown) => setup, useRouter: () => ({ currentRoute: { value: { path: "/" } }, afterEach: () => {} }), nextTick: (f: () => void) => { f(); },
    RENDER_MARK, RENDER_PAST, useState: (key: string) => ({ value: { [RENDER_MARK]: mark, [RENDER_PAST]: past }[key] }),
    LEDGER: { seed: (at: string) => { seeds.push(at); } }, streaming: () => () => {}, readRedrawn: (keys: string[], ready: Promise<void>) => { void ready.then(() => { again.push(keys); }); },
  };
  Object.assign(globalThis, nuxt);   // what Nuxt imports by itself
  try {
    const plugin = (await import("./changes.client.ts")).default as unknown as (app: { hooks: { hookOnce: (name: string, f: () => void) => void } }) => void;
    plugin({ hooks: { hookOnce: (name, f) => { if (name === "app:suspense:resolve") there.push(f); } } });
    await new Promise(setImmediate);
    const early = again.length;
    for (const f of there) f();
    await new Promise(setImmediate);
    return { early, again, seeds };
  } finally { for (const name of Object.keys(nuxt)) Reflect.deleteProperty(globalThis, name); }
}

test("a page reads again what its server drew on answers of a moment ago, once it is there, and that alone; its feed starts from the mark of its reads, where they all said the same", async () => {
  assert.deepEqual(await loaded("g:1", ["cards"]), { early: 0, again: [["cards"]], seeds: ["g:1"] });
  assert.deepEqual(await loaded("", ["cards"]), { early: 0, again: [["cards"]], seeds: [] }, "the ledger moved meanwhile");
  assert.deepEqual(await loaded("g:1"), { early: 0, again: [], seeds: ["g:1"] });
  assert.deepEqual(await loaded(null), { early: 0, again: [], seeds: [] }, "it read nothing");
});
