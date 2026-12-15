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

/** What every read asks of Nuxt: its cached data by `sameInRequest`, and what a key asked again while its read is under way does
 *  (`dedupe`). On the server it joins that read (`defer`): the shell asks one key from several composables (the boards from four), and
 *  Nuxt's own `cancel` would drop the read under way and send it again for each, so that a page's render read each such key two to four
 *  times and waited for the last. In the browser the newest ask wins (`cancel`): a watch, or the refresh after an act, supersedes a
 *  read under way, whose answer may say the state before the act. */
export function readRule(server: boolean = import.meta.server) {
  return {
    getCachedData: (key: string, app: NuxtApp, ctx: { cause: Cause }) => sameInRequest(key, app, ctx, server),
    dedupe: server ? ("defer" as const) : ("cancel" as const),
  };
}

const RULE = readRule();

/** `useAsyncData` under `key`, by the rules of `readRule`. */
export function useRead<T, D = undefined>(key: MaybeRefOrGetter<string>, fetch: () => Promise<T>, o: Omit<AsyncDataOptions<T, T, [], D>, "getCachedData" | "transform" | "pick" | "dedupe"> = {}) {
  return useAsyncData(key, fetch, { ...o, dedupe: RULE.dedupe, getCachedData: RULE.getCachedData as (k: string, app: NuxtApp, ctx: { cause: Cause }) => T | undefined });
}
