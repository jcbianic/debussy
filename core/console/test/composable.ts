// Runs a composable through its interface, as a page would: called inside a host component's `setup`, mounted in the test DOM, with
// the Nuxt stand-ins and the fake gateway of test/nuxt.ts (the loader, vue-hooks.mjs, auto-imports them into a composable as Nuxt
// would). The timers are node's mocked ones: `tick(ms)` moves them. Call `start()` first in a test, `stop()` after.
import { mock } from "node:test";
import { createApp, defineComponent, nextTick } from "vue";
import { gateway, nuxt, reset } from "./nuxt.ts";

export { gateway, nuxt };

/** Fresh state, and the clock under the test's hand. */
export function start() {
  reset();
  mock.timers.enable({ apis: ["setInterval", "setTimeout", "Date"] });
}
export function stop() { mock.timers.reset(); }

/** Lets the requests in flight answer and the watchers run. */
export async function settle() {
  for (let i = 0; i < 5; i++) { await new Promise((r) => process.nextTick(r)); await nextTick(); }
}

/** Moves the clock by `ms`, then settles. */
export async function tick(ms: number) { mock.timers.tick(ms); await settle(); }

/** Mounts a host whose `setup` calls `use`; returns what it returned, and `unmount`. */
export async function mountComposable<T>(use: () => T) {
  let result!: T;
  const el = document.createElement("div");
  document.body.append(el);
  const app = createApp(defineComponent({ setup() { result = use(); return () => null; } }));
  app.mount(el);
  await settle();
  return { result, unmount: async () => { app.unmount(); el.remove(); await settle(); } };
}
