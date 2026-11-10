// A read of the gateway kept fresh: `useAsyncData` under `key` (a string, or a getter or ref that follows what the read depends on),
// read again every `ms` while a component is mounted and the page is shown, its timer keyed by that same data key (usePolling): two
// components reading the same key share one timer, and a key that changes moves the timer with it. An answer that says the same as the
// data already there leaves it as it is (keepSame): what draws it is not drawn again. `watch` re-reads on a change; `when`, if given, is the
// condition to poll, asked on every tick with the data as it stands (a read of a run is polled only while the run goes). A read whose gateway answer is « not found » stops being polled. `ready` is to await in `<script setup>` so that the first
// read is done on the server. Returns `data`, `error`, `refresh` and `ready`.
import type { Ref, WatchSource } from "vue";

export function usePolledRead<T, D = undefined>(
  key: MaybeRefOrGetter<string>,
  fetch: () => Promise<T>,
  o: { watch?: WatchSource[]; ms?: number; when?: (data: T | D | undefined) => boolean; default?: () => D } = {},
) {
  const held: { data?: Ref<T | D | undefined> } = {};   // the key's data as it stands, once useAsyncData gave it
  const asyncData = useAsyncData(key, () => fetch().then((answer) => keepSame(held.data?.value, answer)), { watch: o.watch, default: o.default });
  const { data, error, refresh } = asyncData;
  held.data = data as Ref<T | D | undefined>;
  const when = o.when;
  // What the gateway says does not exist (404) is not asked for again; `when` narrows it further.
  const polled = () => (isNotFound(error.value) || (when && !when(data.value)) ? Promise.resolve() : refresh());
  usePolling(polled, { key: () => toValue(key), ms: o.ms });
  const ready = asyncData.then(() => undefined);
  return { data, error, refresh, ready };
}
