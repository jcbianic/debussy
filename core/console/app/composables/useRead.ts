// A read of the gateway under a key: Nuxt's `useAsyncData`, with the console's rules of a read, `readRule`. Every read of the console goes
// through here (usePolledRead too), never through `useAsyncData` itself (ESLint, `debussy/one-read`).
//
// What the server draws must be what its payload says, or the browser hydrates onto other text (« Hydration completed but contains
// mismatches »). Nuxt reads a key again on the server each time a component asks for it once the first read has answered: the layout
// draws its header with the first answer, a page that asks the same key afterwards (the upkeep, the instance, the steward) writes a
// second into the payload, and when the gateway moved in between (a run that ended, a restart) the header hydrates onto other text.
import type { AsyncDataOptions, NuxtApp } from "#app";

type Cause = "initial" | "refresh:hook" | "refresh:manual" | "watch";

/** Nuxt's `getCachedData` for every read: on the server, a key already read in this request answers what it answered (one request, one
 *  answer per key, whoever asks); in the browser, Nuxt's own rule (the payload while it hydrates; a refresh reads). */
function sameInRequest(key: string, app: NuxtApp, ctx: { cause: Cause }, server: boolean): unknown {
  if (server && ctx.cause === "initial") return app.payload.data[key];
  if (app.isHydrating) return app.payload.data[key];
  return ctx.cause === "refresh:manual" || ctx.cause === "refresh:hook" ? undefined : app.static.data[key];
}

/** What every read asks of Nuxt: its cached data by `sameInRequest`, what a key asked again while its read is under way does
 *  (`dedupe`), and what a key no reader holds any longer loses (`left`). On the server a key asked again joins the read under way
 *  (`defer`): the shell asks one key from several composables (the boards from four), and Nuxt's own `cancel` would drop the read under
 *  way and send it again for each, so that a page's render read each such key two to four times and waited for the last. In the browser
 *  the newest ask wins (`cancel`): a watch, or the refresh after an act, supersedes a read under way, whose answer may say the state
 *  before the act. */
export function readRule(server: boolean = import.meta.server) {
  return {
    getCachedData: (key: string, app: NuxtApp, ctx: { cause: Cause }) => sameInRequest(key, app, ctx, server),
    dedupe: server ? ("defer" as const) : ("cancel" as const),
    /** Nuxt's own purge, which it skips once `getCachedData` is the console's: a key no reader holds any longer (Nuxt's count,
     *  `_deps`) loses its read (Nuxt's entry) and its answer. The entry holds its readers' closures, and through them the page they
     *  drew: without it a tab kept every page it ever showed. */
    left(app: NuxtApp, key: string) {
      if (app._asyncData[key]?._deps) return;   // another reader holds it, or a new one already
      for (const kept of [app._asyncData, app.payload.data, app.payload._errors]) Reflect.deleteProperty(kept, key);   // plain objects, by key
    },
  };
}

const RULE = readRule();

/** `useAsyncData` under `key`, by the rules of `readRule`; in the browser, what it read is let go once no reader holds its key (`forget`). */
export function useRead<T, D = undefined>(key: MaybeRefOrGetter<string>, fetch: () => Promise<T>, o: Omit<AsyncDataOptions<T, T, [], D>, "getCachedData" | "transform" | "pick" | "dedupe"> = {}) {
  const read = useAsyncData(key, fetch, { ...o, dedupe: RULE.dedupe, getCachedData: RULE.getCachedData as (k: string, app: NuxtApp, ctx: { cause: Cause }) => T | undefined });
  if (import.meta.client && getCurrentScope()) forget(key);
  return read;
}

/** When the reader's scope ends, or its key changes, the key it held is `left`: a tick later, as Nuxt's purge, once Nuxt counted it off
 *  and a page that replaces this one took the keys they share. */
function forget(key: MaybeRefOrGetter<string>) {
  const app = useNuxtApp();
  let held = toValue(key);
  const left = (k: string) => { void nextTick(() => RULE.left(app, k)); };
  watch(() => toValue(key), (k) => { left(held); held = k; }, { flush: "sync" });
  onScopeDispose(() => left(held));
}
