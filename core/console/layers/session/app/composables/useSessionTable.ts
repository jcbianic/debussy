// Le tableau des sessions : ce qu'il montre (recherche, statut, archivées, ordre, page, taille) vit dans l'URL, le serveur filtre, trie et
// découpe, la liste est relue en continu. Tant que rien ne la restreint, c'est un arbre : la page porte les sessions mères, une mère dépliée
// fait lire ses enfants (relus avec la liste, dans le même ordre) ; une recherche ou un statut la met à plat. Changer un filtre ou l'ordre
// ramène à la première page ; changer de page garde le reste. La recherche attend que la frappe s'arrête. Une ligne choisie (sélection)
// s'aperçoit dans le rail ; sans sélection, le rail montre l'état des sessions. Rend les lignes, le total, la capacité, l'état, et un
// setter par réglage.
import type { SessionView, SortKey, StatusFilter } from "../utils/sessions";

const TYPING_MS = 250;

export function useSessionTable() {
  const api = useSessionsApi();
  const route = useRoute();
  const router = useRouter();
  const state = computed(() => parseTableState(route.query));
  const asyncData = useAsyncData("session-table", () => api.list(toListQuery(state.value)), { watch: [state] });
  const { data: listing, error, refresh } = asyncData;

  // Les mères dépliées (par id) et les enfants lus de chacune.
  const open = ref(new Set<string>());
  const children = ref<Record<string, SessionView[]>>({});
  const readChildren = async (id: string) => { children.value = { ...children.value, [id]: (await api.list(childrenQuery(id, state.value))).sessions }; };
  const rereadOpen = () => Promise.all([...open.value].map(readChildren));
  watch(state, () => { void rereadOpen(); });
  usePolling(() => Promise.all([refresh(), rereadOpen()]), { key: "session-table" });

  function toggle(id: string) {
    const next = new Set(open.value);
    if (next.has(id)) next.delete(id);
    else { next.add(id); void readChildren(id); }
    open.value = next;
  }

  const show = (next: TableState) => router.replace({ query: toRouteQuery(next) });
  const change = (patch: Partial<TableState>) => show({ ...state.value, ...patch, page: 1 });
  const text = ref(state.value.q);
  let typing: ReturnType<typeof setTimeout> | undefined;
  watch(text, (q) => { clearTimeout(typing); typing = setTimeout(() => { if (q.trim() !== state.value.q) void change({ q: q.trim() }); }, TYPING_MS); });
  onBeforeUnmount(() => clearTimeout(typing));

  const sessions = computed(() => listing.value?.sessions ?? []);
  const rows = computed(() => (isTree(state.value) ? treeRows(sessions.value, children.value, open.value) : flatRows(sessions.value)));
  const total = computed(() => listing.value?.total ?? 0);
  const bounds = computed(() => pageBounds(total.value, state.value.page, state.value.size));
  // Une page au-delà de la dernière (des sessions ont disparu, une adresse ancienne) : on revient à la dernière.
  watch(bounds, (b) => { if (listing.value && b.page !== state.value.page) void show({ ...state.value, page: b.page }); });

  // La sélection : une session de la table (mère ou enfant lu). Re-cliquer la même, ou la fermer, revient à l'état des sessions.
  const selectedId = ref("");
  const known = computed(() => [...sessions.value, ...Object.values(children.value).flat()]);
  const selected = computed(() => known.value.find((s) => s.id === selectedId.value));
  const select = (id: string) => { selectedId.value = selectedId.value === id ? "" : id; };

  /** À attendre dans `<script setup>` pour que la première lecture soit faite côté serveur. */
  const ready = asyncData.then(() => undefined);

  return {
    ready, listing, rows, total, bounds, error, state, text, open, children, selected, toggle, select,
    setStatus: (status: StatusFilter) => change({ status }),
    setArchived: (archived: boolean) => change({ archived }),
    setSort: (key: SortKey) => change(nextSort(state.value, key)),
    setSize: (size: number) => change({ size }),
    setPage: (page: number) => show({ ...state.value, page }),
  };
}
