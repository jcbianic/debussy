// Un board ouvert : sa lecture et celle de ses cartes (relues en continu), le brouillon de sa définition, et ses actes (poser une carte,
// en déplacer une, enregistrer la définition, parler à son master). La page du board ne parle à la passerelle que par ici.
export function useBoard(id: Ref<string>) {
  const api = useBoardsApi();
  const detail = useAsyncData(() => `board-${id.value}`, () => api.detail(id.value), { watch: [id] });
  const cards = useAsyncData(() => `board-cards-${id.value}`, () => api.cards(id.value), { watch: [id] });
  const { data, error } = detail;
  const refresh = () => Promise.all([detail.refresh(), cards.refresh()]);
  usePolling(refresh);

  const columns = computed(() => (data.value ? boardColumns(data.value.board, cards.data.value?.cards ?? []) : []));
  const strays = computed(() => (data.value ? boardStrays(data.value.board, cards.data.value?.cards ?? []) : []));
  const count = computed(() => cards.data.value?.total ?? 0);

  // Le brouillon de la définition : pris du fichier à la première lecture, gardé tant qu'on l'édite (la relecture ne l'écrase pas).
  const draft = ref("");
  const dirty = computed(() => !!data.value && draft.value !== boardDraft(data.value));
  watch(data, (d, before) => { if (d && (!before || before.board.id !== d.board.id)) draft.value = boardDraft(d); }, { immediate: true });
  const reset = () => { if (data.value) draft.value = boardDraft(data.value); };

  const moving = useAct();
  const editing = useAct();
  const telling = useAct();
  const message = ref("");

  /** Rend true quand la carte a changé d'état ; sinon le refus du board est dans `moving.failure`. */
  const move = (card: number, to: string) => moving.run(async () => { await api.move(card, to); await refresh(); });
  const addCard = (title: string) => moving.run(async () => { await api.addCard(id.value, title); await refresh(); });
  const save = () => editing.run(async () => { await api.edit(id.value, draft.value); await refresh(); reset(); });
  const tell = () => telling.run(async () => { await api.tell(id.value, message.value); message.value = ""; await refresh(); });

  /** À attendre dans `<script setup>` pour que la première lecture soit faite côté serveur. */
  const ready = Promise.all([detail, cards]).then(() => undefined);
  return { ready, data, error, columns, strays, count, draft, dirty, reset, message, moving, editing, telling, move, addCard, save, tell };
}
