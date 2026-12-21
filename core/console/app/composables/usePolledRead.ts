import type { Ref, WatchSource } from "vue";

// The layout draws before its page and awaits every read it started (`settledReads`): what the server draws must be what its payload says, or the browser hydrates onto other text.
const begun = new WeakMap<object, Promise<unknown>[]>();   // per request, on the server only

export function settledReads(): Promise<void> {
  return Promise.allSettled(begun.get(useNuxtApp()) ?? []).then(() => undefined);
}

export function usePolledRead<T, D = undefined>(
  key: MaybeRefOrGetter<string>,
  fetch: () => Promise<T>,
  o: { watch?: WatchSource[]; ms?: number; when?: (data: T | D | undefined) => boolean; during?: () => boolean; outside?: boolean; default?: () => D } = {},
) {
  const held: { data?: Ref<T | D | undefined> } = {};
  const asyncData = useRead(key, () => fetch().then((answer) => keepSame(held.data?.value, answer)), { watch: o.watch, default: o.default });
  const { data, error, refresh } = asyncData;
  held.data = data as Ref<T | D | undefined>;
  const when = o.when;
  const polled = () => (isNotFound(error.value) || (when && !when(data.value)) ? Promise.resolve() : refresh());
  usePolling(polled, { key: () => toValue(key), ms: o.ms, during: o.during, outside: o.outside });
  const ready = asyncData.then(() => undefined);
  if (import.meta.server) { const app = useNuxtApp(); begun.set(app, [...(begun.get(app) ?? []), ready]); }
  return { data, error, refresh, ready };
}
