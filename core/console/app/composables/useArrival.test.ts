import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, startEach, tick } from "../../test/composable.ts";
import { useArrival } from "./useArrival.ts";

startEach(import.meta.url);

const LATE_MS = 120;

const at = (path: string) => ({ path, name: path, params: {}, meta: {} });
/** A router and Nuxt's hooks, played by the test. */
function shell() {
  const heard = { before: new Set<(to: unknown, from: unknown) => void>(), after: new Set<(to: unknown, from: unknown, failure?: unknown) => void>(), error: new Set<(e: unknown, to: unknown) => void>(), hooks: new Set<[string, () => void]>() };
  const add = <T>(set: Set<T>) => (f: T) => { set.add(f); return () => { set.delete(f); }; };
  const current = { value: at("/a") };
  return {
    heard,
    router: { beforeEach: add(heard.before), afterEach: add(heard.after), onError: add(heard.error), currentRoute: current } as never,
    hook: (name: string, then: () => void) => { const h: [string, () => void] = [name, then]; heard.hooks.add(h); return () => { heard.hooks.delete(h); }; },
    click: (path: string) => { for (const f of heard.before) f(at(path), current.value); },
    fails: (path: string) => { for (const f of heard.after) f(at(path), current.value, new Error("cancelled")); },
    breaks: (path: string) => { for (const f of heard.error) f(new Error("chunk"), at(path)); },
    reach: (path: string) => { current.value = at(path); },
    says: (name: string) => { for (const [n, f] of heard.hooks) if (n === name) f(); },
  };
}
async function arrival() {
  const s = shell();
  const m = await mountComposable(() => useArrival(s.router, s.hook as never));
  return { ...s, ...m, seen: () => [m.result.to.value?.path ?? null, m.result.late.value] };
}

test("the page asked for is known at the click, late once it has taken its time, over once drawn", async () => {
  const a = await arrival();
  a.click("/b");
  assert.deepEqual(a.seen(), ["/b", false]);
  await tick(LATE_MS);
  assert.deepEqual(a.seen(), ["/b", true]);
  a.says("page:finish");
  assert.deepEqual(a.seen(), ["/b", true], "what finished is not the page asked for");
  a.reach("/b"); a.says("page:finish");
  assert.deepEqual(a.seen(), [null, false]);
  await a.unmount();
});

test("a page that comes sooner is never covered, nor one whose filter alone changes", async () => {
  const a = await arrival();
  a.click("/a");
  assert.deepEqual(a.seen(), [null, false]);
  a.click("/b"); a.reach("/b"); a.says("page:loading:end");
  await tick(LATE_MS * 2);
  assert.deepEqual(a.seen(), [null, false]);
  await a.unmount();
});

test("a click left for another goes to the other; its end says nothing of the one that followed", async () => {
  const a = await arrival();
  a.click("/b"); await tick(LATE_MS);
  a.click("/c"); a.fails("/b"); a.says("page:loading:end");
  assert.deepEqual(a.seen(), ["/c", true]);
  a.fails("/c");
  assert.deepEqual(a.seen(), [null, false]);
  a.click("/d"); a.breaks("/d");
  assert.deepEqual(a.seen(), [null, false], "a page whose code did not come leaves the page it was asked from");
  await a.unmount();
});

test("the layout gone, nothing is heard any more", async () => {
  const a = await arrival();
  a.click("/b");
  await a.unmount();
  assert.deepEqual([a.heard.before.size, a.heard.after.size, a.heard.error.size, a.heard.hooks.size], [0, 0, 0, 0]);
});
