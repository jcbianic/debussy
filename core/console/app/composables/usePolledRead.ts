// A read of the gateway kept fresh: `useAsyncData` under `key` (a string, or a getter or ref that follows what the read depends on),
// read again every `ms` while a component is mounted and the page is shown, its timer keyed by that same data key (usePolling): two
// components reading the same key share one timer, and a key that changes moves the timer with it. An answer that says the same as the
// data already there leaves it as it is (keepSame): what draws it is not drawn again. `watch` re-reads on a change; `when`, if given, is the
// condition to poll, asked on every tick with the data as it stands (a read of a run is polled only while the run goes); `during`, when
// this reader holds the timer at all, read again when it becomes true (usePolling), which leaves another reader of the key polling;
// `outside`, a read of what is outside the ledger (a run's trace, the machine), on its period whatever the gateway says (ADR 0087). A read whose gateway answer is « not found » stops being polled. `ready` is to await in `<script setup>` so that the first
// read is done on the server. Returns `data`, `error`, `refresh` and `ready`.
//
// What the server draws must be what its payload says, or the browser hydrates onto other text (« Hydration completed but contains
// mismatches »). So on the server a key read once in a request is not read again in it (`getCachedData`: the header's card and the page
// that share « host » draw one answer), and the layout, which draws before its page, awaits every read it started (`settledReads`).
import type { Ref, WatchSource } from "vue";

const begun = new WeakMap<object, Promise<unknown>[]>();   // per request, on the server only

/** Resolves when every read begun so far in this request has answered (at once in the browser, which hydrates from the payload). */
export function settledReads(): Promise<void> {
  return Promise.allSettled(begun.get(useNuxtApp()) ?? []).then(() => undefined);
}

export function usePolledRead<T, D = undefined>(
  key: MaybeRefOrGetter<string>,
  fetch: () => Promise<T>,
  o: { watch?: WatchSource[]; ms?: number; when?: (data: T | D | undefined) => boolean; during?: () => boolean; outside?: boolean; default?: () => D } = {},
) {
  const held: { data?: Ref<T | D | undefined> } = {};   // the key's data as it stands, once useAsyncData gave it
  const asyncData = useAsyncData(key, () => fetch().then((answer) => keepSame(held.data?.value, answer)), {
    watch: o.watch,
    default: o.default,
    // On the server, an answer already read in this request; in the browser, Nuxt's own rule (the payload while it hydrates).
    getCachedData: (k, app, ctx) => (import.meta.server && ctx.cause === "initial" ? app.payload.data[k] : app.isHydrating ? app.payload.data[k] : app.static.data[k]),
  });
  const { data, error, refresh } = asyncData;
  held.data = data as Ref<T | D | undefined>;
  const when = o.when;
  // What the gateway says does not exist (404) is not asked for again; `when` narrows it further.
  const polled = () => (isNotFound(error.value) || (when && !when(data.value)) ? Promise.resolve() : refresh());
  usePolling(polled, { key: () => toValue(key), ms: o.ms, during: o.during, outside: o.outside });
  const ready = asyncData.then(() => undefined);
  if (import.meta.server) { const app = useNuxtApp(); begun.set(app, [...(begun.get(app) ?? []), ready]); }
  return { data, error, refresh, ready };
}
