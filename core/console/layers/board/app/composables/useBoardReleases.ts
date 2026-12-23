// read outside the ledger (GitHub, then git on the clone): by the browser alone, only once the lens is wanted (`wanted`), kept a few minutes
import type { BoardReleases } from "../utils/boardDelivered";

const EVERY = 5 * 60_000;

export function useBoardReleases(id: MaybeRefOrGetter<string>, wanted: () => boolean) {
  const api = useBoardsApi();
  const tongue = useTongue();
  const read = browserReads(() => usePolledRead(
    () => `board-releases:${toValue(id)}`,
    async (): Promise<BoardReleases | null> => (wanted() ? await api.releases(toValue(id)) : null),
    { watch: [() => toValue(id), wanted], during: wanted, outside: true, ms: EVERY },
  ));
  const releases = computed(() => read.data.value ?? null);
  const failure = computed(() => (read.error.value ? errorText(read.error.value, tongue.value) : ""));
  // Read while it is asked and not yet answered: the filter says « reading ».
  const reading = computed(() => wanted() && !releases.value && !failure.value);
  return { releases, failure, reading, refresh: read.refresh };
}
