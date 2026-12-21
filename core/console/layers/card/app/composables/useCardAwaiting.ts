// `after(column)` is where a verdict leads: the first card of the board's list that stands in `column`, else `next`; the pill's `next` is `after([])`. A decision never leads the Director to another board.
export function useCardAwaiting(id: Ref<string>, board: () => string | undefined) {
  const { data, cards, refresh } = useCardsAwaiting();
  const count = computed(() => data.value?.boards[board() ?? ""]?.total ?? 0);
  const next = computed(() => cards.value.find((a) => String(a.card.id) !== id.value && a.card.board === (board() ?? "")));
  const after = (column: readonly number[]) => cards.value.find((a) => String(a.card.id) !== id.value && a.card.board === (board() ?? "") && column.includes(a.card.id)) ?? next.value;
  return { count, next, after, refresh };
}
