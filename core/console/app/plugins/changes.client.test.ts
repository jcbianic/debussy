import { mock, test } from "node:test";
import assert from "node:assert/strict";
import { RENDER_MARK, RENDER_PAST } from "../utils/polling.ts";

/** What a page asks to read again, before it is there then once it is, and the mark its feed starts from: its server read it at `mark` ("" for none), `past` on answers of a moment ago. It drew `cards` and
 *  `account`, was refused `stays`, had no answer in time for `update`, and the browser came to it `by` that kind of navigation, for which `size` bytes were transferred. */
async function loaded(mark: string | null, past: string[] = [], by = "navigate", size = 9000) {
  const again: string[][] = [], seeds: string[] = [], there: (() => void)[] = [];
  const came = mock.method(performance, "getEntriesByType", () => [{ type: by, transferSize: size }]);
  const nuxt = {
    defineNuxtPlugin: (setup: unknown) => setup, useRouter: () => ({ currentRoute: { value: { path: "/" } }, afterEach: () => {} }), nextTick: (f: () => void) => { f(); },
    RENDER_MARK, RENDER_PAST, useState: (key: string) => ({ value: { [RENDER_MARK]: mark, [RENDER_PAST]: past }[key] }),
    LEDGER: { seed: (at: string) => { seeds.push(at); } }, streaming: () => () => {}, readRedrawn: (keys: string[], ready: Promise<void>) => { void ready.then(() => { again.push(keys); }); },
  };
  Object.assign(globalThis, nuxt);   // what Nuxt imports by itself
  try {
    const plugin = (await import("./changes.client.ts")).default as unknown as (app: object) => void;
    plugin({ payload: { data: { cards: [], account: null, update: undefined }, _errors: { cards: undefined, stays: { statusCode: 500 }, update: undefined } }, hooks: { hookOnce: (name: string, f: () => void) => { if (name === "app:suspense:resolve") there.push(f); } } });
    await new Promise(setImmediate);
    const early = again.length;
    for (const f of there) f();
    await new Promise(setImmediate);
    return { early, again, seeds };
  } finally { came.mock.restore(); for (const name of Object.keys(nuxt)) Reflect.deleteProperty(globalThis, name); }
}

test("a page reads again what its server drew on answers of a moment ago, once it is there, and that alone; its feed starts from the mark of its reads, where they all said the same", async () => {
  assert.deepEqual(await loaded("g:1", ["cards"]), { early: 0, again: [["cards"]], seeds: ["g:1"] });
  assert.deepEqual(await loaded("", ["cards"]), { early: 0, again: [["cards"]], seeds: [] }, "the ledger moved meanwhile");
  assert.deepEqual(await loaded("g:1"), { early: 0, again: [], seeds: ["g:1"] });
  assert.deepEqual(await loaded(null), { early: 0, again: [], seeds: [] }, "it read nothing");
});

test("a page the browser takes from its own copy of it (Back, a tab it had put to sleep) reads again all its server drew, what it was refused too, once it is there; one it loads anew, only what was of a moment ago", async () => {
  assert.deepEqual(await loaded("g:1", ["cards"], "back_forward", 0), { early: 0, again: [["cards", "account", "stays"]], seeds: ["g:1"] });
  assert.deepEqual(await loaded("g:1", [], "back_forward", 0), { early: 0, again: [["cards", "account", "stays"]], seeds: ["g:1"] }, "nothing was old when it was drawn");
  assert.deepEqual(await loaded("g:1", [], "back_forward", 300), { early: 0, again: [["cards", "account", "stays"]], seeds: ["g:1"] }, "a browser that counts the headers of its copy");
  assert.deepEqual(await loaded("g:1", ["cards"], "back_forward"), { early: 0, again: [["cards"]], seeds: ["g:1"] }, "Back to a page reached inside the console: its server has just drawn it");
  assert.deepEqual(await loaded("g:1", ["cards"], "reload"), { early: 0, again: [["cards"]], seeds: ["g:1"] });
});
