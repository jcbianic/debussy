export function useBoardList(query: Ref<string> = ref("")) {
  const api = useBoardsApi();
  const { ready, data, error, refresh } = usePolledRead(...readOf(() => boardReads(api).list(query.value.trim())), { watch: [query] });   // `unloaded`: the folder's files, in the gateway's mark
  const boards = computed(() => data.value?.boards ?? []);
  const total = computed(() => data.value?.total ?? 0);
  const unloaded = computed(() => data.value?.unloaded ?? []);
  const pending = computed(() => data.value?.pending ?? []);
  return { ready, data, boards, total, unloaded, pending, error, refresh };
}
