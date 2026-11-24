// A list of cards, read again and again from the query the page gives (its cache key): the newest first, or in a state's order.
export function useCardList(query: Ref<Record<string, string | number>>) {
  const api = useCardsApi();
  const { ready, data, error, refresh } = usePolledRead(() => `cards:${JSON.stringify(query.value)}`, () => api.list(query.value));
  const cards = computed(() => data.value?.cards ?? []);
  const total = computed(() => data.value?.total ?? 0);
  return { ready, data, cards, total, error, refresh };
}
