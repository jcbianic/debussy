export function useBoardEvolution(detail: Ref<{ board: { id: string } } | null | undefined>, open: Ref<boolean>) {
  const evolution = useEvolution();
  const from = computed(() => `board:${detail.value?.board.id ?? ""}`);
  const mode = ref<"talk" | "request" | "card">("talk");
  const shown = ref<{ card: number; session: string } | null>(null);
  const asking = useAct();
  const active = computed(() => open.value && evolution.available.value && !!detail.value);
  const read = usePolledRead(() => `board-evolutions-${detail.value?.board.id ?? ""}`, () => (active.value ? evolution.open(from.value) : Promise.resolve(null)), {
    watch: [active], when: () => active.value,
  });
  const requests = computed(() => read.data.value?.cards ?? []);
  const handlerOf = (card: number) => read.data.value?.activity[card]?.handler ?? "";
  /** The handler's session of the request shown: the one the card's activity gives now (a relief changes it), else the one it was born with. */
  const session = computed(() => (mode.value === "card" && shown.value ? handlerOf(shown.value.card) || shown.value.session : ""));
  /** The request shown has no handler session yet: the board's capacity holds it back. */
  const waiting = computed(() => mode.value === "card" && !!shown.value && !session.value);
  return {
    available: evolution.available, mode, shown, requests, session, waiting, asking,
    activity: computed(() => read.data.value?.activity ?? {}),
    begin: () => { mode.value = "request"; },
    leave: () => { mode.value = "talk"; shown.value = null; },
    pick: (card: { id: number }) => { shown.value = { card: card.id, session: handlerOf(card.id) }; mode.value = "card"; },
    say: async (text: string, files: File[]) => { if (shown.value) await evolution.tell(shown.value.card, text, files); },
    ask: (text: string, files: File[]) => asking.run(async () => {
      const out = await evolution.ask(text, files, from.value);
      shown.value = { card: out.card.id, session: out.session };
      mode.value = "card";
      await read.refresh();
    }),
  };
}
