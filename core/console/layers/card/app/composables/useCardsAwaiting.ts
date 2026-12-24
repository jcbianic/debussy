// What awaits the Director. `error` is set when the last read failed: no card listed is then no proof that none waits.
/** On every board, shared under « cards-awaiting ». `during`: when this caller polls it. */
export function useCardsAwaiting(during?: () => boolean) {
  const api = useCardsApi();
  const { ready, data, error, refresh } = usePolledRead(...readOf(cardReads(api).awaiting()), { during });
  const cards = computed(() => data.value?.cards ?? []);
  return { ready, data, cards, error, refresh };
}

/** On one board (`""`: not known yet, nothing is read), under the key the board's page reads it by: a card opened from its board draws what the board read. */
export function useCardsAwaitingOn(board: () => string) {
  const api = useCardsApi();
  const { data, error, refresh } = usePolledRead(() => `board-awaiting-${board()}`, async () => (board() ? soon(api.awaiting(board())) : null));
  const cards = computed(() => data.value?.cards ?? []);
  return { data, cards, error, refresh };
}
