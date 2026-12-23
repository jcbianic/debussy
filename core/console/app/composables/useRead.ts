// A read of the gateway under a key: Nuxt's `useAsyncData`, with the console's rules of a read, `readRule`. Every read of the console goes
// through here (usePolledRead too), never through `useAsyncData` itself (ESLint, `debussy/one-read`).
//
// What the server draws must be what its payload says, or the browser hydrates onto other text (« Hydration completed but contains
// mismatches »). Nuxt reads a key again on the server each time a component asks for it once the first read has answered: the layout
// draws its header with the first answer, a page that asks the same key afterwards (the upkeep, the instance, the steward) writes a
// second into the payload, and when the gateway moved in between (a run that ended, a restart) the header hydrates onto other text.
import type { AsyncDataOptions, NuxtApp } from "#app";
import type { Ref } from "vue";

type Cause = "initial" | "refresh:hook" | "refresh:manual" | "watch";

/** How many answers the tab keeps of the keys no reader holds any longer: a page holds twenty to forty keys, so the last page or two. */
const KEPT = 64;

/** The acts this tab made (a write through useGateway that succeeded): an answer kept from before the last one says the state the act
 *  changed, so a page seen again after it is read before it is drawn (the card archived must not show on its board for a moment). */
let acts = 0;
/** Said by useGateway once a write of this tab succeeded. */
export function acted() { acts += 1; LEDGER.acted(); }

/** Nuxt's `getCachedData` for every read: on the server, a key already read in this request answers what it answered (one request, one
 *  answer per key, whoever asks); in the browser, the payload while it hydrates, then, to a new reader that reads at once (`now`), the
 *  key's last answer if the tab kept it and that read did not fail: a page seen again draws at once, and the key is read again behind it,
 *  whose answer wins, a failure included. A reader that does not read at once is given no answer it would not read again, nor is one that
 *  draws only what it read (`fresh`, useRead), nor a key left before the tab's last act (`stale`); a refresh reads. */
function sameInRequest(key: string, app: NuxtApp, ctx: { cause: Cause }, server: boolean, now: boolean, stale: (key: string) => boolean): unknown {
  if (server && ctx.cause === "initial") return app.payload.data[key];
  if (app.isHydrating) return app.payload.data[key];
  if (now && ctx.cause === "initial" && app.payload.data[key] !== undefined && !app.payload._errors[key] && !stale(key)) {
    queueMicrotask(() => { const read = app._asyncData[key]; if (read?._deps) void read.execute(); });   // once Nuxt holds the key's read
    return app.payload.data[key];
  }
  return ctx.cause === "refresh:manual" || ctx.cause === "refresh:hook" ? undefined : app.static.data[key];
}

/** What every read asks of Nuxt: its cached data by `sameInRequest` (`getCachedData`, and `getCachedDataFresh` for a reader that does
 *  not read at once or draws only what it read), what a key asked again while its read is under way does (`dedupe`), and what a key no reader holds any longer
 *  loses (`left`). On the server a key asked again joins the read under way (`defer`): the shell asks one key from several composables
 *  (the boards from four), and Nuxt's own `cancel` would drop the read under way and send it again for each, so that a page's render read
 *  each such key two to four times and waited for the last. In the browser the newest ask wins (`cancel`): a watch, or the refresh after
 *  an act, supersedes a read under way, whose answer may say the state before the act. But a reader's first ask joins it (`first`), for
 *  the same reason as at the server, unless that read began before the tab's last act. */
export function readRule(server: boolean = import.meta.server, kept: number = KEPT, done: () => number = () => acts) {
  const gone = new Map<string, number>();   // the keys no reader holds, whose answers the tab keeps, with the acts made when each was left: the oldest left first
  const begun = new Map<string, number>();   // the keys whose read is under way, with the acts made when it began
  const stale = (key: string) => (gone.get(key) ?? done()) < done();
  const getCachedData = (key: string, app: NuxtApp, ctx: { cause: Cause }) => sameInRequest(key, app, ctx, server, true, stale);
  const getCachedDataFresh = (key: string, app: NuxtApp, ctx: { cause: Cause }) => sameInRequest(key, app, ctx, server, false, stale);
  return {
    getCachedData,
    getCachedDataFresh,
    /** A reader's own: `getCachedDataFresh` for one that does not read at once or draws only what it read (useRead's `fresh`). */
    cached: (o: { immediate?: boolean; fresh?: boolean }) => (o.immediate === false || o.fresh ? getCachedDataFresh : getCachedData),
    dedupe: server ? ("defer" as const) : ("cancel" as const),
    /** What a reader's first ask of `key` does while a read of it is under way. */
    first: (key: string) => (server || (begun.get(key) ?? done()) === done() ? ("defer" as const) : ("cancel" as const)),
    /** `fetch`, its read noted as under way until it ends. */
    noted<T>(key: string, fetch: () => Promise<T>): Promise<T> {
      if (server) return fetch();
      const at = done();
      begun.set(key, at);
      return fetch().finally(() => { if (begun.get(key) === at) begun.delete(key); });
    },
    /** Nuxt's own purge, which it skips once `getCachedData` is the console's: a key no reader holds any longer (Nuxt's count,
     *  `_deps`) loses its read (Nuxt's entry), which holds its readers' closures, and through them the page they drew: without it a
     *  tab kept every page it ever showed. Its answer is kept among the last `kept` keys left, for the page seen again; beyond, the
     *  oldest are forgotten, but one read again meanwhile. */
    left(app: NuxtApp, key: string) {
      if (app._asyncData[key]?._deps) return;   // another reader holds it, or a new one already
      Reflect.deleteProperty(app._asyncData, key);   // plain objects, by key
      gone.delete(key);
      gone.set(key, done());
      for (const old of [...gone.keys()].slice(0, Math.max(0, gone.size - kept))) {
        gone.delete(old);
        if (!app._asyncData[old]) for (const answers of [app.payload.data, app.payload._errors]) Reflect.deleteProperty(answers, old);
      }
    },
  };
}

const RULE = readRule();

let inBrowser = false;   // set while `browserReads` runs its `make`

/** What `make` starts to read is not read by the server (`server: false` of Nuxt), unless `server` says the page shown draws it (card 596, ADR 0104 D1):
 *  the word goes where the decision is taken. Only a read *begun* during this synchronous call is concerned (`make` is called in a `setup`, where they all begin);
 *  the flag is given back at the end, after a throw and when nested. */
export function browserReads<R>(make: () => R, server = false): R {
  const outer = inBrowser;
  inBrowser = !server;
  try { return make(); } finally { inBrowser = outer; }
}

/** `useAsyncData` under `key`, by the rules of `readRule`; in the browser, what it read is let go once no reader holds its key (`forget`).
 *  `fresh`: the reader draws only what it read, never the key's kept answer of a page seen again, for its page fixes something on the
 *  first answer (what the Director read, ADR 0102; the tab or the version a card opens on; the page of a list the address says), which a
 *  kept answer would fix on the past. Every reader of a key says the same (Nuxt asks the first). */
export function useRead<T, D = undefined>(key: MaybeRefOrGetter<string>, fetch: () => Promise<T>, o: Omit<AsyncDataOptions<T, T, [], D>, "getCachedData" | "transform" | "pick" | "dedupe"> & { fresh?: boolean } = {}) {
  const { fresh, ...given } = o;
  const options = { ...given, ...(inBrowser ? { server: false } : {}), dedupe: RULE.first(toValue(key)) as "cancel" | "defer", getCachedData: RULE.cached(o) as (k: string, app: NuxtApp, ctx: { cause: Cause }) => T | undefined };
  const read = useAsyncData(key, () => RULE.noted(toValue(key), fetch), options);
  options.dedupe = RULE.dedupe;   // Nuxt took the first ask's when it made the read, and reads it here for each one after: a watch, a refresh
  if (import.meta.client && getCurrentScope()) forget(key);
  return read;
}

/** The read behind each `ready`, for `readAnswered`. */
const behind = new WeakMap<Promise<unknown>, Ref<string>>();

/** A reader's `ready`: its thenable, its read remembered. */
export function readReady(read: PromiseLike<unknown> & { status: Ref<string> }): Promise<undefined> {
  const ready = Promise.resolve(read.then(() => undefined));
  behind.set(ready, read.status);
  return ready;
}

/** Resolves once the read behind a `ready` (of `readReady`) has answered what it has under way. `ready` does not say it of a page seen
 *  again: drawn on the key's kept answer, it resolves at once, and the key is read again behind it (`sameInRequest`), in a microtask
 *  queued before this one is waited for. */
export function readAnswered(ready: Promise<unknown>): Promise<void> {
  return ready.then(() => new Promise<void>((done) => {
    const status = behind.get(ready);
    if (status?.value !== "pending") return done();
    const stop = watch(status, (now) => { if (now !== "pending") { stop(); done(); } });
  }));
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
