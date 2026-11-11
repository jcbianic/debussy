// The other cards that await the Director, read again and again: what the header of a card's page offers, and where a decision leads.
// `others` leaves out the open card; `next` is the one that has waited longest on the open card's board (a decision never leads
// the Director to another board).
export function useCardAwaiting(id: Ref<string>, board: () => string | undefined) {
  const api = useCardsApi();
  const { data, refresh } = usePolledRead(() => "cards-awaiting", () => api.awaiting());
  const others = computed(() => (data.value?.cards ?? []).filter((a) => String(a.card.id) !== id.value));
  const next = computed(() => others.value.find((a) => a.card.board === (board() ?? "")));
  return { others, next, refresh };
}
