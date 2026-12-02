// Runs a composable through its interface, as a page would: called inside a host component's `setup`, mounted in the test DOM, with
// the Nuxt stand-ins and the fake gateway of test/nuxt.ts (the loader, vue-hooks.mjs, auto-imports them into a composable as Nuxt
// would). The timers are node's mocked ones: `tick(ms)` moves them. `startEach(import.meta.url)` at the head of a file calls `start()`
// before each of its tests and `stop()` after.
import { afterEach, beforeEach, mock } from "node:test";
import { fileURLToPath } from "node:url";
import { createApp, defineComponent, nextTick, shallowRef, type App } from "vue";
import { LEDGER } from "../app/utils/polling.ts";
import { assertNoMissingKey, forgetMissingKeys, i18n } from "./i18n.ts";
import { gateway, nuxt, reset } from "./nuxt.ts";

export { gateway, nuxt, shallowRef };   // shallowRef: for a layer outside the console, which cannot import vue itself

/** Fresh state (the gateway, Nuxt's, the ledger's feed), and the clock under the test's hand. */
export function start() {
  reset();
  LEDGER.said(""); LEDGER.lost();   // the console's one feed, fresh: no mark yet (a test's first one is no move), the stream closed
  mock.timers.enable({ apis: ["setInterval", "setTimeout", "Date"] });
}

const mounted = new Set<App>();   // what mountComposable mounted and no unmount() gave back yet

/** The clock given back. A composable still mounted fails the test that mounted it: the timers it holds are shared by key
 * (utils/polling.ts), and would tick, or never again, for the tests of every file after it (`pnpm test` runs them in one process). */
export function stop() {
  mock.timers.reset();
  const left = [...mounted];
  mounted.clear();
  for (const app of left) app.unmount();
  if (left.length) throw new Error(`${left.length} composable(s) left mounted: await the unmount() of what mountComposable mounts`);
}

/** `start()` before each test of the file at `url` (its `import.meta.url`), `stop()` after: of that file only, for every file's tests
 * run in one process (`pnpm test`), where a hook at the head of a file would run for them all. */
export function startEach(url: string) {
  const mine = (t: { filePath?: string }) => t.filePath === fileURLToPath(url);
  beforeEach((t) => { if (mine(t)) start(); });
  afterEach((t) => { if (mine(t)) stop(); });
}

/** Lets the requests in flight answer and the watchers run. */
export async function settle() {
  for (let i = 0; i < 5; i++) { await new Promise((r) => process.nextTick(r)); await nextTick(); }
}

/** Moves the clock by `ms`, then settles. */
export async function tick(ms: number) { mock.timers.tick(ms); await settle(); }

/** Mounts a host whose `setup` calls `use`; returns what it returned, and `unmount`, to await before the test ends (`stop`). */
export async function mountComposable<T>(use: () => T) {
  let result!: T;
  const el = document.createElement("div");
  document.body.append(el);
  const app = createApp(defineComponent({ setup() { result = use(); return () => null; } }));
  forgetMissingKeys();
  app.use(i18n);
  app.mount(el);
  mounted.add(app);
  await settle();
  assertNoMissingKey();
  return { result, unmount: async () => { mounted.delete(app); app.unmount(); el.remove(); await settle(); } };
}
