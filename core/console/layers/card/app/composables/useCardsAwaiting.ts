// Every card that awaits the Director, on every board, read again and again (shared under « cards-awaiting »): the brick lists them, those
// that ask an answer first, the longest wait first in each. The Home groups them by board; the header of a card's page keeps its board's
// own (useCardAwaiting). `error` is set when the last read failed: no card listed is then no proof that none waits.
export function useCardsAwaiting() {
  const api = useCardsApi();
  const { ready, data, error, refresh } = usePolledRead("cards-awaiting", () => api.awaiting());
  const cards = computed(() => data.value?.cards ?? []);
  return { ready, data, cards, error, refresh };
}
