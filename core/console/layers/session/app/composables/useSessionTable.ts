import type { SessionView, SortKey, StatusFilter } from "../utils/sessions";

const TYPING_MS = 250;

export function useSessionTable() {
  const api = useSessionsApi();
  const route = useRoute();
  const router = useRouter();
  const state = computed(() => parseTableState(route.query));
  const { ready, data: listing, error } = usePolledRead("session-table", () => api.list(toListQuery(state.value)), { watch: [state] });

  const open = ref(new Set<string>());
  const subs = ref<Record<string, SessionView[]>>({});
  const readSubs = async (id: string) => {
    const read = keepSame(subs.value[id], (await api.list(subSessionsQuery(id, state.value))).sessions);
    if (read !== subs.value[id]) subs.value = { ...subs.value, [id]: read };
  };
  const rereadOpen = () => Promise.all([...open.value].map(readSubs));
  watch(state, () => { void rereadOpen(); });
  usePolling(rereadOpen, { key: "session-table-open" });

  function toggle(id: string) {
    const next = new Set(open.value);
    if (next.has(id)) next.delete(id);
    else { next.add(id); void readSubs(id); }
    open.value = next;
  }

  const show = (next: TableState) => router.replace({ query: toRouteQuery(next) });
  const change = (patch: Partial<TableState>) => show({ ...state.value, ...patch, page: 1 });
  const text = ref(state.value.q);
  let typing: ReturnType<typeof setTimeout> | undefined;
  watch(text, (q) => { clearTimeout(typing); typing = setTimeout(() => { if (q.trim() !== state.value.q) void change({ q: q.trim() }); }, TYPING_MS); });
  onBeforeUnmount(() => clearTimeout(typing));

  const sessions = computed(() => listing.value?.sessions ?? []);
  const rows = computed(() => (isTree(state.value) ? treeRows(sessions.value, subs.value, open.value) : flatRows(sessions.value)));
  const total = computed(() => listing.value?.total ?? 0);
  const bounds = computed(() => pageBounds(total.value, state.value.page, state.value.size));
  watch(bounds, (b) => { if (listing.value && b.page !== state.value.page) void show({ ...state.value, page: b.page }); });

  const selectedId = ref("");
  const known = computed(() => [...sessions.value, ...Object.values(subs.value).flat()]);
  const selected = computed(() => known.value.find((s) => s.id === selectedId.value));
  const select = (id: string) => { selectedId.value = selectedId.value === id ? "" : id; };

  return {
    ready, listing, rows, total, bounds, error, state, text, open, subs, selected, toggle, select,
    setStatus: (status: StatusFilter) => change({ status }),
    setArchived: (archived: boolean) => change({ archived }),
    setSort: (key: SortKey) => change(nextSort(state.value, key)),
    setSize: (size: number) => change({ size }),
    setPage: (page: number) => show({ ...state.value, page }),
  };
}
