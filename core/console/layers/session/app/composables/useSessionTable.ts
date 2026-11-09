// The table of sessions: what it shows (search, status, archived, order, page, size) lives in the URL, the server filters, sorts and slices, the
// list is read again and again. As long as nothing narrows it, these are trees: the page carries the roots, an unfolded session has its
// sub-sessions read (read again with the list, in the same order); a search or a status makes it flat. Changing a filter or the order goes back
// to the first page; changing page keeps the rest. The search waits for the typing to stop. A chosen row (selection) is previewed in the rail;
// without a selection, the rail shows the state of the sessions. Returns the rows, the total, the capacity, the state, and a setter per setting.
import type { SessionView, SortKey, StatusFilter } from "../utils/sessions";

const TYPING_MS = 250;

export function useSessionTable() {
  const api = useSessionsApi();
  const route = useRoute();
  const router = useRouter();
  const state = computed(() => parseTableState(route.query));
  const asyncData = useAsyncData("session-table", () => api.list(toListQuery(state.value)), { watch: [state] });
  const { data: listing, error, refresh } = asyncData;

  // The unfolded sessions (by id) and the sub-sessions read for each.
  const open = ref(new Set<string>());
  const subs = ref<Record<string, SessionView[]>>({});
  const readSubs = async (id: string) => { subs.value = { ...subs.value, [id]: (await api.list(subSessionsQuery(id, state.value))).sessions }; };
  const rereadOpen = () => Promise.all([...open.value].map(readSubs));
  watch(state, () => { void rereadOpen(); });
  usePolling(() => Promise.all([refresh(), rereadOpen()]), { key: "session-table" });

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
  // A page beyond the last (sessions disappeared, an old address): go back to the last.
  watch(bounds, (b) => { if (listing.value && b.page !== state.value.page) void show({ ...state.value, page: b.page }); });

  // The selection: a session of the table (a root or a sub-session read). Clicking the same one again, or closing it, goes back to the
  // state of the sessions.
  const selectedId = ref("");
  const known = computed(() => [...sessions.value, ...Object.values(subs.value).flat()]);
  const selected = computed(() => known.value.find((s) => s.id === selectedId.value));
  const select = (id: string) => { selectedId.value = selectedId.value === id ? "" : id; };

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);

  return {
    ready, listing, rows, total, bounds, error, state, text, open, subs, selected, toggle, select,
    setStatus: (status: StatusFilter) => change({ status }),
    setArchived: (archived: boolean) => change({ archived }),
    setSort: (key: SortKey) => change(nextSort(state.value, key)),
    setSize: (size: number) => change({ size }),
    setPage: (page: number) => show({ ...state.value, page }),
  };
}
