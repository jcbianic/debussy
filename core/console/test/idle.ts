// The browser's idle turns, given by the test: what a long list draws after its first rows (utils/fromTop.ts) waits for one. happy-dom has none, and a slice
// then comes 16 ms later, which a loaded machine lets go by before the test has looked at the first rows.
// Installed by each test, not by a hook, which would run for every file of the process.
import type { TestContext } from "node:test";

export function idling(t: TestContext) {
  const asked = new Map<number, () => void>();
  let n = 0;
  t.after(() => { Reflect.deleteProperty(globalThis, "requestIdleCallback"); Reflect.deleteProperty(globalThis, "cancelIdleCallback"); });
  Object.assign(globalThis, { requestIdleCallback: (then: () => void) => { asked.set(++n, then); return n; }, cancelIdleCallback: (id: number) => { asked.delete(id); } });
  return { asked, turn: () => { const all = [...asked.values()]; asked.clear(); for (const then of all) then(); } };
}
