// An open board, on its cards: its read and its cards in its columns (both light, neither reads a file: read again and again),
// the form of a new card, and its acts (put a card on it, move one, relaunch one, speak to its master from the rail). The board's cards page
// speaks to the gateway only through here; its configuration, through useBoardConfig.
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
  const telling = useAct();
  const relaunching = useAct();
  const newCard = ref(emptyNewBoardCard());
  const open = ref(false);
  const message = ref("");

  /** Returns true when the card changed state; otherwise the board's refusal is in `moving.failure`. */
  const move = (card: number, to: string) => moving.run(async () => { await api.move(card, to); await refresh(); });
  /** The form's card put on the board: the dialog closes and the form empties. */
  const addCard = () => adding.run(async () => { await api.addCard(id.value, newCard.value); open.value = false; newCard.value = emptyNewBoardCard(); await refresh(); });
  /** A card's orchestrator asked where it is (started when it has none); a refusal (the pause) is in `relaunching.failure`. */
  const relaunch = (card: number) => relaunching.run(async () => { await api.relaunch(card); await refresh(); });
  /** The message to the board's master, which the first one starts. */
  const tell = () => telling.run(async () => { await api.tell(id.value, message.value); message.value = ""; await detail.refresh(); });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = Promise.all([detail, cards]).then(() => undefined);
  return { ready, data, error, columns, strays, count, moving, move, relaunching, relaunch, newCard, open, adding, addCard, message, telling, tell };
}
