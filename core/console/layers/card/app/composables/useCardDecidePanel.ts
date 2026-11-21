// The verdict of a card, taken in a panel the layout holds (any page opens it by putting `?decide=N` in the address: the board's tiles and
// pill do): its detail is read while the panel is open (under the key of the card's page, so that both share it), its verdict is the card's
// own (useCardDecide); once taken, the pieces it was taken on stay in view. The next card is the first of the open card's board that awaits a verdict (never one that asks: an answer is given
// on the card's page), the longest wait first, leaving out the one open. After a verdict the board's cards are read again and the panel stays on the card, which offers « Carte suivante » (a button, never
// by itself); with none left, it closes and says so in a toast.
const NOTHING_LEFT = "Plus rien à trancher sur ce board.";

export function useCardDecidePanel() {
  const api = useCardsApi();
  const route = useRoute();
  const router = useRouter();
  const id = computed(() => { const n = Number(route.query.decide); return Number.isInteger(n) && n > 0 ? n : 0; });
  const toast = useToast();
  const go = (n: number) => {
    const { decide: _, ...rest } = route.query;
    return router.replace({ query: n ? { ...rest, decide: String(n) } : rest });
  };
  /** Shows the card `n` in the panel. */
  const show = (n: number) => go(n);
  const open = computed({ get: () => id.value > 0, set: (to: boolean) => { if (!to) void go(0); } });

  const read = usePolledRead(() => `card-${id.value}`, () => (id.value ? api.detail(String(id.value)) : Promise.resolve(null)), { watch: [id], when: () => id.value > 0 });
  const detail = computed(() => read.data.value ?? null);
  const awaited = computed(() => detail.value?.awaited ?? []);
  // The pieces stay once the verdict is taken (the card awaits nothing more, so the brick names none): the Director still reads what he decided on.
  const kept = shallowRef<{ id: number; pieces: Schemas["ArtifactView"][] }>({ id: 0, pieces: [] });
  const pieces = computed(() => {
    const now = cardDecidePieces(awaited.value);
    return now.length || kept.value.id !== id.value ? now : kept.value.pieces;
  });
  watch(pieces, (now) => { if (now.length && detail.value?.awaited.length) kept.value = { id: id.value, pieces: now }; });
  const answers = computed(() => cardDecideAnswers(detail.value?.groups ?? []));
  const texts = useCardTexts(() => String(id.value), () => pieces.value);   // read apart from the card, as the card's page reads a deposit
  const awaiting = useCardsAwaiting();
  const others = computed(() => awaiting.cards.value.filter((a) => a.word === "awaits" && a.card.board === detail.value?.card.board && a.card.id !== id.value));
  const next = computed(() => others.value[0]);
  const remaining = computed(() => others.value.length);

  const { deciding, decide: send } = useCardDecide(() => String(id.value), async () => { await Promise.all([read.refresh(), awaiting.refresh()]); });
  /** After a verdict the panel stays on the card (it says the verdict is taken) and offers the next one as a button; with none left it
   *  closes, saying nothing is left to decide. */
  const decide = async (choice: CardChoice) => {
    if (!(await send(choice)) || next.value) return;
    toast.add({ title: NOTHING_LEFT });
    await go(0);
  };
  /** Leaves this card for the next one, undecided. */
  const skip = () => { if (next.value) void show(next.value.card.id); };
  return { open, id, detail, awaited, pieces, answers, texts, deciding, decide, next, remaining, skip, show, error: read.error };
}
