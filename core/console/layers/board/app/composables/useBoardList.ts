// The list of boards, read again and again, searched by `query` (in the id and the name, by the gateway). Without a search, the sidebar
// shares the same read (same key) for its badge.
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
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, data, boards, total, unloaded, pending, error, refresh };
}
