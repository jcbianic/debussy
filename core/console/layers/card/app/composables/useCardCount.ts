// How many cards there are, not archived (one light read: the listing of one card carries its total), read again and again: the badge of
// the tab Cartes of the Observabilité page, on every tab of it. `null` until it is read.
export function useCardCount(): ComputedRef<number | null> {
  const api = useCardsApi();
  const { data } = usePolledRead("cards:count", () => api.list({ limit: 1 }).then((l) => l.total));
  return computed(() => data.value ?? null);
}
