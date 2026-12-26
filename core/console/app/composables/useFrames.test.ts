import { test, type TestContext } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, startEach } from "../../test/composable.ts";
import { useFrames } from "./useFrames.ts";

startEach(import.meta.url);

/* The frames, held for the test to give. For its own time only (`t.mock` restores): the tests of every file share one process, where a hook of this file would run at each of them. */
function held(t: TestContext) {
  const waiting = new Map<number, (now: number) => void>();
  let asked = 0;
  t.mock.method(globalThis, "requestAnimationFrame", (f: (now: number) => void) => { waiting.set(++asked, f); return asked; });
  t.mock.method(globalThis, "cancelAnimationFrame", (id: number) => { waiting.delete(id); });
  const frame = (now: number) => { const due = [...waiting.values()]; waiting.clear(); for (const f of due) f(now); };
  return { waiting, frame };
}

test("the loop runs while the step moves and stops at rest; the step is told the time gone by, never more than 50 ms", async (t) => {
  const { waiting, frame } = held(t);
  const seen: [number, number][] = [];
  const m = await mountComposable(() => useFrames((now, dt) => { seen.push([now, dt]); return seen.length % 3 !== 0; }));
  m.result.kick();
  frame(100); frame(120); frame(1000);
  assert.deepEqual(seen, [[100, 16], [120, 20], [1000, 50]]);
  assert.equal(waiting.size, 0, "at rest, nothing waits for a frame");
  m.result.kick();
  frame(5000);
  assert.deepEqual(seen.at(-1), [5000, 16], "a loop begun again counts from nothing");
  await m.unmount();
});

test("two kicks start one loop", async (t) => {
  const { waiting } = held(t);
  const m = await mountComposable(() => useFrames(() => true));
  m.result.kick(); m.result.kick();
  assert.equal(waiting.size, 1);
  await m.unmount();
});

test("the loop is cancelled with what mounted it", async (t) => {
  const { waiting } = held(t);
  const m = await mountComposable(() => useFrames(() => true));
  m.result.kick();
  await m.unmount();
  assert.equal(waiting.size, 0);
});

test("under reduced motion nothing starts: asked for, or else the system's", async (t) => {
  const { waiting } = held(t);
  const asks = await mountComposable(() => useFrames(() => true, { reduced: () => true }));
  asks.result.kick();
  assert.deepEqual([asks.result.calm.value, waiting.size], [true, 0]);
  await asks.unmount();
  const real = globalThis.matchMedia;
  globalThis.matchMedia = ((q: string) => ({ matches: q === "(prefers-reduced-motion: reduce)" })) as never;
  try {
    const system = await mountComposable(() => useFrames(() => true, { reduced: () => undefined }));
    system.result.kick();
    assert.deepEqual([system.result.calm.value, waiting.size], [true, 0]);
    await system.unmount();
  } finally { globalThis.matchMedia = real; }
});
