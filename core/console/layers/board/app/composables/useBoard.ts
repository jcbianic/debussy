// Un board ouvert sur ses cartes : sa lecture et celle de ses cartes dans ses colonnes (relues en continu), et ses actes (poser une carte,
// elle s'y crée, en déplacer une). La page des cartes du board ne parle à la passerelle que par ici ; sa configuration passe par useBoardConfig.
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
  const card = ref(emptyNewBoardCard());
  const open = ref(false);

  /** Rend true quand la carte a changé d'état ; sinon le refus du board est dans `moving.failure`. */
  const move = (card: number, to: string) => moving.run(async () => { await api.move(card, to); await refresh(); });
  /** La carte du formulaire posée sur le board ; la fenêtre se ferme et le formulaire se vide. */
  const addCard = () => adding.run(async () => { await api.addCard(id.value, card.value); open.value = false; card.value = emptyNewBoardCard(); await refresh(); });

  /** À attendre dans `<script setup>` pour que la première lecture soit faite côté serveur. */
  const ready = Promise.all([detail, cards]).then(() => undefined);
  return { ready, data, error, columns, strays, count, moving, move, card, open, adding, addCard };
}
