// An open board, on its cards: its read and its cards in its columns (both light, neither reads a file: read again and again),
// the form of a new card, the arming dialog (the issues of one of its groups, read on GitHub when it opens, never polled), its capacity
// held against its cards (who works, who waits, the lever and its preview, which the brick computes), and its
// acts (put a card on it, arm one from an issue, move one, relaunch one, speak to its master from the rail). The board's cards page
// speaks to the gateway only through here; its configuration, through useBoardConfig.
export function useBoard(id: Ref<string>) {
  const api = useBoardsApi();
  const detail = usePolledRead(() => `board-${id.value}`, () => api.detail(id.value), { watch: [id] });
  const cards = usePolledRead(() => `board-cards-${id.value}`, () => api.cards(id.value), { watch: [id] });
  const { data, error } = detail;
  const refresh = () => Promise.all([detail.refresh(), cards.refresh()]);

  const columns = computed(() => cards.data.value?.columns ?? []);
  const strays = computed(() => cards.data.value?.strays ?? []);
  const count = computed(() => cards.data.value?.total ?? 0);
  const turns = computed(() => cards.data.value?.turns ?? { capacity: 0, active: [], queue: [] });
  const awaiting = computed(() => boardAwaiting(cards.data.value));
  const inLine = computed(() => boardInLine(cards.data.value));
  /** The lever's value, which follows the board's capacity until it is moved; its preview is asked of the brick, and dropped when the
   * value comes back to the capacity. */
  const draft = ref(0);
  const preview = ref<BoardPreview | null>(null);
  const previewing = useAct();
  const capacitating = useAct();
  watch(() => turns.value.capacity, (n) => { draft.value = n; preview.value = null; }, { immediate: true });
  watch(draft, (n) => {
    if (n === turns.value.capacity) { preview.value = null; return; }
    void previewing.run(async () => { const found = await api.preview(id.value, n); if (n === draft.value) preview.value = found; });
  });
  /** The lever's value set as the board's capacity. */
  const setCapacity = () => capacitating.run(async () => { await api.capacity(id.value, draft.value); await refresh(); });
  const moving = useAct();
  const adding = useAct();
  const telling = useAct();
  const relaunching = useAct();
  const newCard = ref(emptyNewBoardCard());
  const open = ref(false);
  const message = ref("");
  const arming = ref(emptyBoardArming());
  const armOpen = ref(false);
  const armable = ref<BoardArmable | null>(null);
  const reading = useAct();
  const armed = useAct();

  /** Returns true when the card changed state; otherwise the board's refusal is in `moving.failure`. */
  const move = (card: number, to: string) => moving.run(async () => { await api.move(card, to); await refresh(); });
  /** The form's card put on the board: the dialog closes and the form empties. */
  const addCard = () => adding.run(async () => { await api.addCard(id.value, newCard.value); open.value = false; newCard.value = emptyNewBoardCard(); await refresh(); });
  /** A card's orchestrator asked where it is (started when it has none); a refusal (the pause) is in `relaunching.failure`. */
  const relaunch = (card: number) => relaunching.run(async () => { await api.relaunch(card); await refresh(); });
  /** The issues of the form's group, read on GitHub now: when the dialog opens, when its group changes, on « Relire ». A read for a
   * group the form has left since is dropped. */
  const readIssues = () => reading.run(async () => {
    const group = arming.value.group;
    const found = await api.issues(id.value, group);
    if (group === arming.value.group) armable.value = found;
  });
  watch(armOpen, (opened) => { if (opened) void readIssues(); });
  watch(() => arming.value.group, () => { armable.value = null; if (armOpen.value) void readIssues(); });
  /** The issue chosen armed into a card of the board: the dialog closes and the form empties. */
  const arm = () => armed.run(async () => { await api.arm(id.value, arming.value); armOpen.value = false; arming.value = emptyBoardArming(); await refresh(); });
  /** The message to the board's master, which the first one starts. */
  const tell = () => telling.run(async () => { await api.tell(id.value, message.value); message.value = ""; await detail.refresh(); });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = Promise.all([detail.ready, cards.ready]).then(() => undefined);
  return { ready, data, error, columns, strays, count, turns, awaiting, inLine, draft, preview, previewing, capacitating, setCapacity, moving, move, relaunching, relaunch, newCard, open, adding, addCard, arming, armOpen, armable, reading, readIssues, armed, arm, message, telling, tell };
}
