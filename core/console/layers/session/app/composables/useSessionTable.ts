// Le tableau des sessions : ce qu'il montre (recherche, statut, archivées, page, taille) vit dans l'URL, le serveur filtre et découpe, la liste est
// relue en continu. Changer un filtre ramène à la première page ; changer de page garde les filtres. La recherche attend que la frappe
// s'arrête. Rend la page de sessions, leur total, la capacité, et un setter par réglage.
const TYPING_MS = 250;

export function useSessionTable() {
  const api = useSessionsApi();
  const route = useRoute();
  const router = useRouter();
  const state = computed(() => parseTableState(route.query));
  const asyncData = useAsyncData("session-table", () => api.list(toListQuery(state.value)), { watch: [state] });
  const { data: listing, error, refresh } = asyncData;
  usePolling(refresh, { key: "session-table" });

  const show = (next: TableState) => router.replace({ query: toRouteQuery(next) });
  const change = (patch: Partial<TableState>) => show({ ...state.value, ...patch, page: 1 });
  const text = ref(state.value.q);
  let typing: ReturnType<typeof setTimeout> | undefined;
  watch(text, (q) => { clearTimeout(typing); typing = setTimeout(() => { if (q.trim() !== state.value.q) void change({ q: q.trim() }); }, TYPING_MS); });
  onBeforeUnmount(() => clearTimeout(typing));

  const sessions = computed(() => listing.value?.sessions ?? []);
  const total = computed(() => listing.value?.total ?? 0);
  const bounds = computed(() => pageBounds(total.value, state.value.page, state.value.size));
  // Une page au-delà de la dernière (des sessions ont disparu, une adresse ancienne) : on revient à la dernière.
  watch(bounds, (b) => { if (listing.value && b.page !== state.value.page) void show({ ...state.value, page: b.page }); });

  /** À attendre dans `<script setup>` pour que la première lecture soit faite côté serveur. */
  const ready = asyncData.then(() => undefined);

  return {
    ready, listing, sessions, total, bounds, error, state, text,
    setStatus: (status: StatusFilter) => change({ status }),
    setArchived: (archived: boolean) => change({ archived }),
    setSize: (size: number) => change({ size }),
    setPage: (page: number) => show({ ...state.value, page }),
  };
}
