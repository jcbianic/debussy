import type { Ref, WatchSource } from "vue";

// The layout draws before its page and awaits every read it started (`settledReads`): what the server draws must be what its payload says, or the browser hydrates onto other text.
const begun = new WeakMap<object, Promise<unknown>[]>();   // per request, on the server only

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
  const asyncData = useRead(key, fetch, { watch: o.watch, default: o.default, immediate: shown(), fresh: o.fresh, polled: true, make: (answer) => keepSame(held.data?.value, answer) });
  const { data, error, refresh } = asyncData;
  held.data = data as Ref<T | D | undefined>;
  // Nuxt reads a key that changes at once for a reader that read at once at setup, or when the old key held data: a reader hidden at
  // setup, then shown, whose read failed, would wait for its timer to read its new key (up to 30 s while the ledger is quiet).
  if (o.during) watch(() => toValue(key), () => { if (shown() && asyncData.status.value === "idle") void refresh(); });
  const when = o.when;
  const polled = () => (isNotFound(error.value) || (when && !when(data.value)) || (!o.outside && !error.value && readFollowed(toValue(key))) ? Promise.resolve() : refresh());
  usePolling(polled, { key: () => toValue(key), ms: o.ms, during: o.during, outside: o.outside, age: () => readAge(toValue(key)) });
  const ready = readReady(asyncData);
  if (import.meta.server) { const app = useNuxtApp(); begun.set(app, [...(begun.get(app) ?? []), ready]); }
  return { data, error, refresh, ready };
}
