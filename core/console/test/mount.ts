// Mounts a presenter in the test DOM: its props in; what it draws, and the events it emits, out. Its props stay reactive (`set`).
import { createApp, h, nextTick, reactive, type Component, type InjectionKey } from "vue";
import { assertNoMissingKey, forgetMissingKeys, i18n } from "./i18n.ts";

/** The timer as the process has it: a region's test runs under the mocked clock of test/composable.ts, which would never fire the wait below. */
const realSetTimeout = globalThis.setTimeout;

export async function mount(component: Component, props: Record<string, unknown> = {}, slots?: Record<string, () => unknown>, provided: [InjectionKey<never> | symbol, unknown][] = []) {
  const emitted: Record<string, unknown[][]> = {};
  const listen = (e: string) => [`on${e[0]!.toUpperCase()}${e.slice(1)}`, (...args: unknown[]) => (emitted[e] ??= []).push(args)];
  const listeners = Object.fromEntries(((component as { emits?: string[] }).emits ?? []).map(listen));
  const state = reactive({ ...props });
  const el = document.createElement("div");
  document.body.append(el);
  const app = createApp({ render: () => h(component, { ...listeners, ...state }, slots as never) });
  forgetMissingKeys();
  app.use(i18n);   // $t, useI18n and <i18n-t>, in French
  for (const [key, value] of provided) app.provide(key as symbol, value);
  app.mount(el);
  await nextTick();
  assertNoMissingKey();
  // Vue drops an event fired in the same millisecond its listener was attached (a stamp guard): a test that presses a key at once would lose it now and then.
  await new Promise((r) => realSetTimeout(r, 2));
  return {
    emitted,
    unmount: () => { app.unmount(); el.remove(); },
    find: (selector: string) => el.querySelector(selector),
    findAll: (selector: string) => [...el.querySelectorAll(selector)],
    set: async (more: Record<string, unknown>) => { Object.assign(state, more); await nextTick(); },
  };
}
