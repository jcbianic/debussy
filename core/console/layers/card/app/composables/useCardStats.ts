// Every working board on one line (`GET /cards/stats`, the brick's reading of the ledger alone), shared under « cards-stats » and read again when the
// ledger moves (usePolledRead). `error` is set when the last read failed: no line is then no proof that there is no board. `during`: when this
// caller polls it (the layout: while the Home is shown).
export function useCardStats(during?: () => boolean) {
  const api = useCardsApi();
  const { ready, data, error, refresh } = usePolledRead("cards-stats", () => api.lines(), { during });
  const lines = computed(() => data.value?.boards);
  return { ready, data, lines, error, refresh };
}
