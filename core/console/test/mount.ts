// Mounts a presenter in the test DOM: its props in; what it draws, the events it emits and the components it draws again (`updates`)
// out. Its props stay reactive (`set`).
// What a test leaves mounted is unmounted once it ends: every file's tests run in one process (`pnpm test`), where a presenter left mounted would be
// redrawn at each change of language (`inLanguage`) by every test after it.
import { afterEach } from "node:test";
import { createApp, h, nextTick, reactive, ref, type Component, type InjectionKey } from "vue";
import { assertNoMissingKey, forgetMissingKeys, i18n } from "./i18n.ts";

// `useStickyScroll` is a Nuxt auto-import, here a global. The files of a process share their globals and several delete theirs after each test, so a
// mount installs a still stand-in when none is there; a test that counts `follow` installs its own.
const stillScroll = () => ({ atBottom: ref(true), measure() {}, toBottom() {}, follow() {}, leave() {} });

const mounted = new Set<() => void>();
afterEach(() => { for (const unmount of [...mounted]) unmount(); });

const realSetImmediate = globalThis.setImmediate;   // the wait below, under a clock that a test has mocked whole, would never end

export async function mount(component: Component, props: Record<string, unknown> = {}, slots?: Record<string, (...args: never[]) => unknown>, provided: [InjectionKey<never> | symbol, unknown][] = []) {
  (globalThis as Record<string, unknown>).useStickyScroll ??= stillScroll;
  const emitted: Record<string, unknown[][]> = {};
  const listen = (e: string) => [`on${e[0]!.toUpperCase()}${e.slice(1)}`, (...args: unknown[]) => (emitted[e] ??= []).push(args)];
  const listeners = Object.fromEntries(((component as { emits?: string[] }).emits ?? []).map(listen));
  const state = reactive({ ...props });
  const el = document.createElement("div");
  document.body.append(el);
  const app = createApp({ render: () => h(component, { ...listeners, ...state }, slots as never) });
  const updates = new Map<string, number>();   // the components drawn again since the mount, by name: what a tick at rest must leave empty
  app.mixin({ beforeUpdate(this: { $options: { __name?: string; name?: string } }) { const name = this.$options.__name ?? this.$options.name ?? "?"; updates.set(name, (updates.get(name) ?? 0) + 1); } });
  forgetMissingKeys();
  app.use(i18n);
  for (const [key, value] of provided) app.provide(key as symbol, value);
  app.mount(el);
  const unmount = () => { if (mounted.delete(unmount)) { app.unmount(); el.remove(); } };
  mounted.add(unmount);
  await nextTick();
  assertNoMissingKey();
  await new Promise((r) => realSetImmediate(r));   // what it waited for as it was set up has come (an async component, the reads of a region), and it is drawn with it
  return {
    emitted,
    unmount,
    find: (selector: string) => el.querySelector(selector),
    findAll: (selector: string) => [...el.querySelectorAll(selector)],
    set: async (more: Record<string, unknown>) => { Object.assign(state, more); await nextTick(); },
    /** Opens the sections that are closed, as their reader does: what one holds is made the first time it opens (BaseFold). */
    unfold: async () => { for (const head of el.querySelectorAll<HTMLElement>(".fold__head[aria-expanded=false]")) head.click(); await nextTick(); },
    /** The components drawn again since the mount (or the last call), by name, and forgets them. */
    updates: () => { const drawn = Object.fromEntries(updates); updates.clear(); return drawn; },
  };
}
