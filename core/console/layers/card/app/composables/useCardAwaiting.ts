// What awaits the Director on the open card's board, read again and again: what the header of a card's page offers, and where a decision leads.
// `count` is the brick's tally for the board (the sidebar's and the board's figure, the open card among it when it waits); `next` is the first
// other card of the board the brick lists: the cards that ask an answer, then those that await a verdict, the longest wait first in each (a
// decision never leads the Director to another board).
export function useCardAwaiting(id: Ref<string>, board: () => string | undefined) {
  const { data, cards, refresh } = useCardsAwaiting();
  const count = computed(() => data.value?.boards[board() ?? ""]?.total ?? 0);
  const next = computed(() => cards.value.find((a) => String(a.card.id) !== id.value && a.card.board === (board() ?? "")));
  return { count, next, refresh };
}
