// An open board, on its cards: its read and its cards in its columns (read again and again), the form of a new card or of a new type,
// and its acts (put a card on it, move one, ask its author session for a card type). The board's cards page speaks to the gateway only through here; its configuration, through useBoardConfig.
export function useBoard(id: Ref<string>) {
  const api = useBoardsApi();
  const detail = useAsyncData(() => `board-${id.value}`, () => api.detail(id.value), { watch: [id] });
  const cards = useAsyncData(() => `board-cards-${id.value}`, () => api.cards(id.value), { watch: [id] });
  const { data, error } = detail;
  const refresh = () => Promise.all([detail.refresh(), cards.refresh()]);
  usePolling(refresh);

  const columns = computed(() => cards.data.value?.columns ?? []);
  const strays = computed(() => cards.data.value?.strays ?? []);
  const count = computed(() => cards.data.value?.total ?? 0);
  const moving = useAct();
  const adding = useAct();
  const newCard = ref(emptyNewBoardCard());
  const open = ref(false);
  const newType = ref(emptyNewBoardType());
  const typing = ref(false);
  const asking = useAct();

  /** Returns true when the card changed state; otherwise the board's refusal is in `moving.failure`. */
  const move = (card: number, to: string) => moving.run(async () => { await api.move(card, to); await refresh(); });
  /** The form's card put on the board: the dialog closes and the form empties. */
  const addCard = () => adding.run(async () => { await api.addCard(id.value, newCard.value); open.value = false; newCard.value = emptyNewBoardCard(); await refresh(); });

  /** The form's type asked of the board's author session; the page goes to that session, where it writes it. */
  const askType = () => asking.run(async () => {
    const told = await api.askType(id.value, toBoardTypeRequest(newType.value));
    typing.value = false;
    newType.value = emptyNewBoardType();
    await navigateTo(`/sessions/${encodeURIComponent(told.name)}`);
  });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = Promise.all([detail, cards]).then(() => undefined);
  return { ready, data, error, columns, strays, count, moving, move, newCard, open, adding, addCard, newType, typing, asking, askType };
}
