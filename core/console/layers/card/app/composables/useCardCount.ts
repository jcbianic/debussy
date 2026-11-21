// How many cards there are, not archived (one light read: the listing of one card carries its total), read again and again: the badge of
// the tab Cartes of the Observabilité page, on every tab of it, polled `during` what the caller says (the layout: while a tab of it is shown).
// `null` until it is read.
export function useCardCount(during?: () => boolean): ComputedRef<number | null> {
  const api = useCardsApi();
  const { data } = usePolledRead("cards:count", () => api.list({ limit: 1 }).then((l) => l.total), { during });
  return computed(() => data.value ?? null);
}
