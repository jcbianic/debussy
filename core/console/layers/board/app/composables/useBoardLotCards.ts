// The cards a lot carries, read as the board's page reads them under `?lot=` (card 598): the same read (`GET /cards/board/{id}?lot=`), under a key of its own,
// `board-lot-cards-<board>-<lot>`, so the page of a lot and the board's page never share a filter. Read again with the ledger (usePolledRead).
export function useBoardLotCards(board: MaybeRefOrGetter<string>, lot: MaybeRefOrGetter<string>) {
  const api = useBoardsApi();
  const read = usePolledRead(() => `board-lot-cards-${toValue(board)}-${toValue(lot)}`, () => api.cards(toValue(board), "", "", toValue(lot)), { watch: [() => toValue(board), () => toValue(lot)] });
  const columns = computed(() => read.data.value?.columns ?? []);
  const failure = computed(() => (read.error.value ? String(read.error.value) : ""));
  return { columns, failure, ready: read.ready, refresh: read.refresh, read: computed(() => read.data.value != null) };
}
