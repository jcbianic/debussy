// Mounted in the test DOM with the Nuxt stand-ins and the fake gateway of test/nuxt.ts (vue-hooks.mjs auto-imports them as Nuxt would). The timers
// are node's mocked ones: `tick(ms)` moves them.
import { afterEach, beforeEach, mock } from "node:test";
import { fileURLToPath } from "node:url";
import { createApp, defineComponent, nextTick, shallowRef, type App } from "vue";
import { LEDGER, ledgerFeed } from "../app/utils/polling.ts";
import { assertNoMissingKey, forgetMissingKeys, i18n } from "./i18n.ts";
import { gateway, nuxt, reset } from "./nuxt.ts";
import "./mount.ts";   // its hook before the ones below: what a test left mounted goes while the clock it was mounted under still stands

export { gateway, nuxt, shallowRef };   // shallowRef: for a layer outside the console, which cannot import vue itself

export function start() {
  reset();
  // The console's one feed, as it is born: no mark yet (a test's first one is no move), the stream closed, no act of another test under way nor what it woke, whose timer went with that test's clock.
  Object.defineProperties(LEDGER, Object.getOwnPropertyDescriptors(ledgerFeed()));
  mock.timers.enable({ apis: ["setInterval", "setTimeout", "Date"] });
}

const mounted = new Set<App>();

/* A composable still mounted fails the test that mounted it: the timers it holds are shared by key (utils/polling.ts) and would tick, or never again, for the tests of every file after it (`pnpm test` runs them in one process). */
export function stop() {
  mock.timers.reset();
  const left = [...mounted];
  mounted.clear();
  for (const app of left) app.unmount();
  if (left.length) throw new Error(`${left.length} composable(s) left mounted: await the unmount() of what mountComposable mounts`);
}

/* One pair of hooks for all the files that ask: every file's tests run in one process (`pnpm test`), where each file's own pair would run at every test of them all. */
const asking = new Set<string | undefined>();
const mine = (t: { filePath?: string }) => asking.has(t.filePath);
beforeEach((t) => { if (mine(t)) start(); });
afterEach((t) => { if (mine(t)) stop(); });

export function startEach(url: string) { asking.add(fileURLToPath(url)); }

export async function settle() {
  for (let i = 0; i < 5; i++) { await new Promise((r) => process.nextTick(r)); await nextTick(); }
}

/** `ms` go by, a second at a time: what was asked in one is answered before the next, as a gateway would (a read is not asked again on top of itself). */
export async function tick(ms: number) {
  for (let left = ms; left > 1000; left -= 1000) { mock.timers.tick(1000); await settle(); }
  mock.timers.tick(ms > 1000 ? ms % 1000 || 1000 : ms);
  await settle();
}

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

/** The pages a gesture leads its reader to when they go elsewhere before the gateway answers `route`: none is (`useLead`). */
export async function ledOnceGone(route: string, answer: unknown, gesture: () => Promise<unknown>) {
  let answered!: () => void;
  gateway.on(route, () => new Promise((done) => { answered = () => done(answer); }));
  const over = gesture();
  await settle();
  nuxt.route.path = "/elsewhere";
  answered();
  await over;
  await settle();   // a region's gesture is not awaited by the event that asks it
  return nuxt.navigations;
}
