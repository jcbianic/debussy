// Shared under « cards-awaiting ». `error` is set when the last read failed: no card listed is then no proof that none waits. `during`: when this caller polls it.
export function useCardsAwaiting(during?: () => boolean) {
  const api = useCardsApi();
  const { ready, data, error, refresh } = usePolledRead("cards-awaiting", () => api.awaiting(), { during });
  const cards = computed(() => data.value?.cards ?? []);
  return { ready, data, cards, error, refresh };
}
