// A read of the gateway kept fresh: `useRead` under `key` (a string, or a getter or ref that follows what the read depends on),
// read again every `ms` while a component is mounted and the page is shown, its timer keyed by that same data key (usePolling): two
// components reading the same key share one timer, and a key that changes moves the timer with it. An answer that says the same as the
// data already there leaves it as it is (keepSame): what draws it is not drawn again. `watch` re-reads on a change; `when`, if given, is the
// condition to poll, asked on every tick with the data as it stands (a read of a run is polled only while the run goes); `during`, when
// this reader reads at all: while it is false it reads nothing, its first read included, on the server neither (the layout's reads that
// only the Home shows, on every other page), and gives its timer back, which leaves another reader of the key polling; it reads at once
// when it becomes true (usePolling), and when its key changes while it is true;
// `fresh`, a reader drawn only from what it read, never from a kept answer (useRead);
// `outside`, a read of what is outside the ledger (a run's trace, the machine), on its period whatever the gateway says (ADR 0087). A read whose gateway answer is « not found » stops being polled. `ready` is to await in `<script setup>` so that the first
// read is done on the server. Returns `data`, `error`, `refresh` and `ready`.
//
// What the server draws must be what its payload says, or the browser hydrates onto other text (« Hydration completed but contains
// mismatches »). So on the server a key read once in a request is not read again in it (useRead: the header's card and the page that
// share « host » draw one answer), and the layout, which draws before its page, awaits every read it started (`settledReads`).
import type { Ref, WatchSource } from "vue";

const begun = new WeakMap<object, Promise<unknown>[]>();   // per request, on the server only

/** Resolves when every read begun so far in this request has answered (at once in the browser, which hydrates from the payload). */
export function settledReads(): Promise<void> {
  return Promise.allSettled(begun.get(useNuxtApp()) ?? []).then(() => undefined);
}

export function usePolledRead<T, D = undefined>(
  key: MaybeRefOrGetter<string>,
  fetch: () => Promise<T>,
  o: { watch?: WatchSource[]; ms?: number; when?: (data: T | D | undefined) => boolean; during?: () => boolean; outside?: boolean; fresh?: boolean; default?: () => D } = {},
) {
  const held: { data?: Ref<T | D | undefined> } = {};   // the key's data as it stands, once useRead gave it
  const shown = () => !o.during || o.during();
  const asyncData = useRead(key, () => fetch().then((answer) => keepSame(held.data?.value, answer)), { watch: o.watch, default: o.default, immediate: shown(), fresh: o.fresh });
  const { data, error, refresh } = asyncData;
  held.data = data as Ref<T | D | undefined>;
  // Nuxt reads a key that changes at once for a reader that read at once at setup, or when the old key held data: a reader hidden at
  // setup, then shown, whose read failed, would wait for its timer to read its new key (up to 30 s while the ledger is quiet).
  if (o.during) watch(() => toValue(key), () => { if (shown() && asyncData.status.value === "idle") void refresh(); });
  const when = o.when;
  // What the gateway says does not exist (404) is not asked for again; `when` narrows it further.
  const polled = () => (isNotFound(error.value) || (when && !when(data.value)) ? Promise.resolve() : refresh());
  usePolling(polled, { key: () => toValue(key), ms: o.ms, during: o.during, outside: o.outside });
  const ready = asyncData.then(() => undefined);
  if (import.meta.server) { const app = useNuxtApp(); begun.set(app, [...(begun.get(app) ?? []), ready]); }
  return { data, error, refresh, ready };
}
