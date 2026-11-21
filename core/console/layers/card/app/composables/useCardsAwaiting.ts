// Every card that awaits the Director, on every board, read again and again (shared under « cards-awaiting »): the brick lists them, those
// that ask an answer first, the longest wait first in each. The Home groups them by board; the header of a card's page keeps its board's
// own (useCardAwaiting). `error` is set when the last read failed: no card listed is then no proof that none waits. `during`: when this
// caller polls it (the layout: while the Home is shown; the verdict panel: while it is open), another caller of it polling all the same.
export function useCardsAwaiting(during?: () => boolean) {
  const api = useCardsApi();
  const { ready, data, error, refresh } = usePolledRead("cards-awaiting", () => api.awaiting(), { during });
  const cards = computed(() => data.value?.cards ?? []);
  return { ready, data, cards, error, refresh };
}
