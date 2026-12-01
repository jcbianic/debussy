// The release of each delivered card of a board, for the release lens of its Delivered tab (ADR 0111, T4): read outside the ledger (GitHub, then git on the clone),
// so it is read only once the lens is wanted (`wanted`: the filter opened, or the axis, or a `release=` in the address), kept a few minutes, and never read again when the ledger
// moves. Without an answer (`failure`, or `answered: false` in what it says) the delivered view stays whole.
import type { BoardReleases } from "../utils/boardDelivered";

const EVERY = 5 * 60_000;   // while the lens stays open: a tag appears on a nightly's pace

export function useBoardReleases(id: MaybeRefOrGetter<string>, wanted: () => boolean) {
  const api = useBoardsApi();
  const tongue = useTongue();
  const read = usePolledRead(
    () => `board-releases:${toValue(id)}`,
    async (): Promise<BoardReleases | null> => (wanted() ? await api.releases(toValue(id)) : null),
    { watch: [() => toValue(id), wanted], during: wanted, outside: true, ms: EVERY },
  );
  const releases = computed(() => read.data.value ?? null);
  const failure = computed(() => (read.error.value ? errorText(read.error.value, tongue.value) : ""));
  // Read while it is asked and not yet answered: the filter says « reading ».
  const reading = computed(() => wanted() && !releases.value && !failure.value);
  return { releases, failure, reading, refresh: read.refresh, settled: read.ready };
}
