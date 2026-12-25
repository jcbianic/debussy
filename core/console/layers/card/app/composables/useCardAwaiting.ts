// What awaits the Director on the card's board, that board's alone: a decision never leads the Director to another board. `after(column)` is where a verdict leads: the first card of the board's list that stands in `column`, else `next`; the pill's `next` is `after([])`.
export function useCardAwaiting(id: Ref<string>) {
  const reads = cardReads();
  const { data: detail } = usePolledRead(...readOf(() => reads.detail(id.value)), { fresh: true });
  const board = () => detail.value?.card.board ?? "";
  const { data, cards, refresh } = useCardsAwaitingOn(board);
  const count = computed(() => data.value?.boards[board()]?.total ?? 0);
  const others = computed(() => cards.value.filter((a) => String(a.card.id) !== id.value));
  const next = computed(() => others.value[0]);
  const after = (column: readonly number[]) => others.value.find((a) => column.includes(a.card.id)) ?? next.value;
  return { count, next, after, refresh };
}
