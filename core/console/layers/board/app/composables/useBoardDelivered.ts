// read only while the tab is shown, again when the ledger moves (/changes, ADR 0087), under one key per board and search
import { deliveredFilter, deliveredQuery, narrowDelivered, withReleases, type BoardDelivered, type BoardReleases, type DeliveredFilter } from "../utils/boardDelivered";

export function useBoardDelivered(id: MaybeRefOrGetter<string>, search: MaybeRefOrGetter<string>, shown: () => boolean, releases: () => BoardReleases | null = () => null) {
  const api = useBoardsApi();
  const tongue = useTongue();
  const read = usePolledRead<BoardDelivered | null>(
    () => `board-delivered:${toValue(id)}:${toValue(search)}`,
    () => (shown() ? api.delivered(toValue(id), toValue(search)) : Promise.resolve(null)),
    { watch: [() => toValue(id), () => toValue(search), shown], during: shown },
  );
  // With a reading of the releases (T4, outside the ledger, on demand) each card carries its release; without one the view is as the brick said it.
  const delivered = computed(() => (read.data.value ? withReleases(read.data.value, releases()) : null));
  const failure = computed(() => (read.error.value ? errorText(read.error.value, tongue.value) : ""));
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
