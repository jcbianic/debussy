// A read of the gateway kept fresh: `useAsyncData` under `key` (a string, or a getter or ref that follows what the read depends on),
// read again every `ms` while a component is mounted, its timer keyed by that same data key (usePolling): two components reading the
// same key share one timer, and a key that changes moves the timer with it. `watch` re-reads on a change; `when`, if given, is the
// condition to poll, asked on every tick with the data as it stands (a read of a run is polled only while the run goes). A read whose gateway answer is « not found » stops being polled. `ready` is to await in `<script setup>` so that the first
// read is done on the server. Returns `data`, `error`, `refresh` and `ready`.
import type { WatchSource } from "vue";

export function usePolledRead<T, D = undefined>(
  key: MaybeRefOrGetter<string>,
  fetch: () => Promise<T>,
  o: { watch?: WatchSource[]; ms?: number; when?: (data: T | D | undefined) => boolean; default?: () => D } = {},
) {
  const asyncData = useAsyncData(key, fetch, { watch: o.watch, default: o.default });
  const { data, error, refresh } = asyncData;
  const when = o.when;
  // What the gateway says does not exist (404) is not asked for again; `when` narrows it further.
  const polled = () => (isNotFound(error.value) || (when && !when(data.value)) ? Promise.resolve() : refresh());
  usePolling(polled, { key: () => toValue(key), ms: o.ms });
  const ready = asyncData.then(() => undefined);
  return { data, error, refresh, ready };
}
