// One light read: the listing of one card carries its total. Polled `during` what the caller says (the layout: while a tab of it is shown).
export function useCardCount(during?: () => boolean): ComputedRef<number | null> {
  const api = useCardsApi();
  const { data } = usePolledRead("cards:count", () => api.list({ limit: 1 }).then((l) => l.total), { during });
  return computed(() => data.value ?? null);
}
