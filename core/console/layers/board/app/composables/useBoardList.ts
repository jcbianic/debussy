// La liste des boards, relue en continu, cherchée par `query` (dans l'id et le nom, côté passerelle). Sans recherche, la barre latérale
// partage la même lecture (même clé) pour son badge.
export function useBoardList(query: Ref<string> = ref("")) {
  const api = useBoardsApi();
  const key = computed(() => `boards:${query.value.trim()}`);
  const asyncData = useAsyncData(key, () => api.list(query.value.trim()), { watch: [query] });
  const { data, error, refresh } = asyncData;
  usePolling(refresh, { key: "boards" });
  const boards = computed(() => data.value?.boards ?? []);
  const total = computed(() => data.value?.total ?? 0);
  const unloaded = computed(() => data.value?.unloaded ?? []);
  const pending = computed(() => data.value?.pending ?? []);
  /** À attendre dans `<script setup>` pour que la première lecture soit faite côté serveur. */
  const ready = asyncData.then(() => undefined);
  return { ready, data, boards, total, unloaded, pending, error, refresh };
}
