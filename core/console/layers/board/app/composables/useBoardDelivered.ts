// What a board delivered, for its Delivered tab (ADR 0111): the cards at a successful end in clusters by theme, as the brick says them
// (GET /cards/board/{id}/delivered, the ledger alone), narrowed by the board's search and by its agent (the cards that agent serves). Read only while the tab is shown (`shown`: none
// otherwise, no call), again when the ledger moves (/changes, ADR 0087), under one key per board and search.
import { deliveredFilter, deliveredQuery, narrowDelivered, withReleases, type BoardDelivered, type BoardReleases, type DeliveredFilter } from "../utils/boardDelivered";

export function useBoardDelivered(id: MaybeRefOrGetter<string>, search: MaybeRefOrGetter<string>, shown: () => boolean, agent: MaybeRefOrGetter<string> = "", releases: () => BoardReleases | null = () => null) {
  const api = useBoardsApi();
  const tongue = useTongue();
  const read = usePolledRead<BoardDelivered | null>(
    () => `board-delivered:${toValue(id)}:${toValue(agent)}:${toValue(search)}`,
    () => (shown() ? api.delivered(toValue(id), toValue(search), toValue(agent)) : Promise.resolve(null)),
    { watch: [() => toValue(id), () => toValue(search), () => toValue(agent), shown], during: shown },
  );
  // With a reading of the releases (T4, outside the ledger, on demand) each card carries its release; without one the view is as the brick said it.
  const delivered = computed(() => (read.data.value ? withReleases(read.data.value, releases()) : null));
  const failure = computed(() => (read.error.value ? errorText(read.error.value, tongue.value) : ""));
  // The shared filters (theme, period, type, mother) live in the URL, beside `?view=`, `?q=` and `?agent=`, which they keep; the read is not narrowed by them (the bar counts « shown / delivered »).
  const route = useRoute();
  const router = useRouter();
  const { zone } = useFormat();
  const filter = computed(() => deliveredFilter(route.query));
  const setFilter = (f: DeliveredFilter) => {
    const kept = Object.fromEntries(Object.entries(route.query).filter(([k]) => !["theme", "from", "to", "type", "parent", "release"].includes(k)));
    return router.replace({ query: { ...kept, ...deliveredQuery(f) } as never, hash: route.hash });
  };
  const clear = () => setFilter(deliveredFilter({}));
  const narrowed = computed(() => (delivered.value ? narrowDelivered(delivered.value, filter.value, zone.value) : null));
  const ready = computed(() => delivered.value !== null);
  return { delivered, narrowed, filter, setFilter, clear, zone, failure, ready, refresh: read.refresh, settled: read.ready };
}
