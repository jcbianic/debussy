// The verdict of a card, taken in a panel the layout holds (any page opens it by putting `?decide=N` in the address: the board's tiles and
// pill do): its detail is read while the panel is open (under the key of the card's page, so that both share it), its verdict is the card's
// own (useCardDecide). Its pieces are all the card's artifacts (cardDecidePieces): those the verdict is taken on first, then the others. The next card is the first of the open card's board that awaits a verdict (never one that asks: an answer is given
// on the card's page), the longest wait first, leaving out the one open. The panel chains: after a verdict the board's cards are read
// again; the card left awaiting nothing, the panel moves on to the next one (read before it goes, so that it never shows « reading » nor
// the old card under the new number), and with none left it closes. A toast tells the verdict. « Carte suivante » goes the same way, and so does « Geler »: the card is frozen (ADR 0059) instead of decided.
export function useCardDecidePanel() {
  const { t } = useI18n();
  const api = useCardsApi();
  const route = useRoute();
  const router = useRouter();
  const id = computed(() => { const n = Number(route.query.decide); return Number.isInteger(n) && n > 0 ? n : 0; });
  const toast = useToast();
  const tongue = useTongue();
  const go = (n: number) => {
    const { decide: _, ...rest } = route.query;
    return router.replace({ query: n ? { ...rest, decide: String(n) } : rest });
  };
  /** Shows the card `n` in the panel. */
  const show = (n: number) => go(n);
  const open = computed({ get: () => id.value > 0, set: (to: boolean) => { if (!to) void go(0); } });

  const read = usePolledRead(() => `card-${id.value}`, () => (id.value ? api.detail(String(id.value)) : Promise.resolve(null)), { watch: [id], when: () => id.value > 0 });
  const ahead = shallowRef<CardDetail | null>(null);   // the card the panel is going to, read before the address changes
  const advancing = ref(false);
  const detail = computed(() => {
    const d = read.data.value;
    if (d && d.card.id === id.value) return d;
    return ahead.value && ahead.value.card.id === id.value ? ahead.value : null;
  });
  const awaited = computed(() => detail.value?.awaited ?? []);
  const pieces = computed(() => (detail.value ? cardDecidePieces(detail.value) : []));
  const answers = computed(() => cardDecideAnswers(detail.value?.groups ?? []));
  const texts = useCardTexts(() => String(id.value), () => pieces.value.filter((p) => p.shows === "markdown" || p.shows === "text").map((p) => p.deposit));   // read apart from the card, as the card's page reads a deposit
  const awaiting = useCardsAwaiting(() => open.value);
  const others = computed(() => awaiting.cards.value.filter((a) => a.word === "awaits" && a.card.board === detail.value?.card.board && a.card.id !== id.value));
  const next = computed(() => others.value[0]);
  const remaining = computed(() => others.value.length);

  const { deciding, decide: send } = useCardDecide(() => String(id.value), async () => { await Promise.all([read.refresh(), awaiting.refresh()]); });
  /** The one way to change card: the card `n` is read first (a failure does not stop the move: the normal reading takes over), then shown. */
  const advance = async (n: number) => {
    advancing.value = true;
    try {
      ahead.value = await api.detail(String(n)).catch(() => null);
      await go(n);
    } finally { advancing.value = false; }
  };
  /** After a verdict the toast tells it; the card read again awaiting nothing, the panel moves on to the next card, or closes when none is left. */
  const decide = async (choice: CardChoice) => {
    const said = cardDecidedText(awaited.value, choice, id.value, tongue.value);   // before the card is read again: its decisions change
    const decided = detail.value?.card;
    if (!(await send(choice))) return;
    if (awaited.value.length || next.value) {
      toast.add({ id: "card-decide-verdict", title: said, duration: 3000, actions: decided ? [{ label: t("card.decide.seeCard"), to: cardPath(decided) }] : [] });
      if (!awaited.value.length && next.value) await advance(next.value.card.id);
      return;
    }
    toast.add({ id: "card-decide-verdict", title: t("card.decide.nothingLeft"), description: said, duration: 3000 });
    await go(0);
  };
  /** Freezes the card (no reason), then goes on to the next, or closes when none is left; a refusal stays on the card, in `failure`. */
  const freezing = useAct();
  const freeze = async () => {
    const n = id.value;
    if (!n) return;
    const frozen = detail.value?.card;
    const gone = next.value;
    if (!(await freezing.run(async () => { await api.pause(String(n), ""); await awaiting.refresh(); }))) return;
    const said = t("card.decide.frozen", { n });
    if (gone) {
      toast.add({ id: "card-decide-verdict", title: said, duration: 3000, actions: frozen ? [{ label: t("card.decide.seeCard"), to: cardPath(frozen) }] : [] });
      await advance(gone.card.id);
      return;
    }
    toast.add({ id: "card-decide-verdict", title: said, duration: 3000 });
    await go(0);
  };
  /** Leaves this card for the next, undecided. */
  const skip = async () => { if (next.value) await advance(next.value.card.id); };
  const busy = computed(() => deciding.busy.value || freezing.busy.value || advancing.value);
  const failure = computed(() => deciding.failure.value || freezing.failure.value);
  return { open, id, detail, awaited, pieces, answers, texts, deciding, busy, failure, decide, freeze, next, remaining, skip, show, error: read.error };
}
