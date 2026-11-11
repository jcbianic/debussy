// The other cards that await the Director, read again and again: what the header of a card's page offers, and where a decision leads.
// `others` leaves out the open card and the cards of other boards; `next` is the one that has waited longest (a decision never
// leads the Director to another board).
export function useCardAwaiting(id: Ref<string>, board: () => string | undefined) {
  const api = useCardsApi();
  const { data, refresh } = usePolledRead(() => "cards-awaiting", () => api.awaiting());
  const others = computed(() => (data.value?.cards ?? []).filter((a) => String(a.card.id) !== id.value && a.card.board === (board() ?? "")));
  const next = computed(() => others.value[0]);
  return { others, next, refresh };
}
