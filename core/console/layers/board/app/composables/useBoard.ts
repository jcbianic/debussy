// An open board: its read and its cards' (read again and again), the draft of its definition, and its acts (put a card, move one, save
// the definition, speak to its master). The board's page speaks to the gateway only through here.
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

  // The definition's draft: taken from the file at the first read, kept while it is edited (reading again does not overwrite it).
  const draft = ref("");
  const dirty = computed(() => !!data.value && draft.value !== boardDraft(data.value));
  watch(data, (d, before) => { if (d && (!before || before.board.id !== d.board.id)) draft.value = boardDraft(d); }, { immediate: true });
  const reset = () => { if (data.value) draft.value = boardDraft(data.value); };

  const moving = useAct();
  const editing = useAct();
  const telling = useAct();
  const message = ref("");

  /** Returns true when the card changed state; otherwise the board's refusal is in `moving.failure`. */
  const move = (card: number, to: string) => moving.run(async () => { await api.move(card, to); await refresh(); });
  const addCard = (title: string) => moving.run(async () => { await api.addCard(id.value, title); await refresh(); });
  const save = () => editing.run(async () => { await api.edit(id.value, draft.value); await refresh(); reset(); });
  const tell = () => telling.run(async () => { await api.tell(id.value, message.value); message.value = ""; await refresh(); });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = Promise.all([detail, cards]).then(() => undefined);
  return { ready, data, error, columns, strays, count, draft, dirty, reset, message, moving, editing, telling, move, addCard, save, tell };
}
