// The request for an evolution from a board's steward panel (ADR 0101): the open requests that came from this board (cards of the instance's own
// board, read again and again while the panel is open), what the panel shows (`talk`: the steward's conversations, `request`: a new request being
// written, `card`: the conversation of a request's handler), and the request itself, asked from `board:<id>` through the shell's useEvolution.
// The handler's session is shown by the panel's own chat: `session` gives its id, empty while the board's capacity holds the handler back (`waiting`).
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
    /** A new request is written. */
    begin: () => { mode.value = "request"; },
    /** Back to the steward's conversations. */
    leave: () => { mode.value = "talk"; shown.value = null; },
    /** A request of the list: its handler's conversation is shown. */
    pick: (card: { id: number }) => { shown.value = { card: card.id, session: handlerOf(card.id) }; mode.value = "card"; },
    /** A message said to the handler of the request shown, through its card (`/cards/{id}/handler`); a refusal is thrown to the sender (the conversation's region), which keeps the draft. */
    say: async (text: string, files: File[]) => { if (shown.value) await evolution.tell(shown.value.card, text, files); },
    /** The request asked: its card is shown with its handler's conversation; true when it went through, a refusal being `asking.failure`. */
    ask: (text: string, files: File[]) => asking.run(async () => {
      const out = await evolution.ask(text, files, from.value);
      shown.value = { card: out.card.id, session: out.session };
      mode.value = "card";
      await read.refresh();
    }),
  };
}
