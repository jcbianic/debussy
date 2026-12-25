// The conversations of a lot's steward (card 598 T3, card 635): read by the lot's route (all of them, archived too, and the post's agent), followed while the page is shown, and said to by the route that reaches the steward from this board.
// The one read is chosen by its key, not its name (an archived name is used again); the name serves only to send. Whether the lot is open is read where the head's gestures write it, in `useBoardLots` (one source: land or reopen from the head and the panel follows at once).
// The conversation itself is the Session layer's region (it reads the session, keeps the draft). A refusal of a message is thrown to the sender, which keeps the draft.
export function useBoardLotTalk(board: MaybeRefOrGetter<string>, lot: MaybeRefOrGetter<string>) {
  const api = useBoardsApi();
  const read = usePolledRead(() => `board-lot-talk-${toValue(board)}-${toValue(lot)}`, () => api.lotTalk(toValue(board), toValue(lot)), { watch: [() => toValue(board), () => toValue(lot)] });
  const talk = read.data;
  const lots = useBoardLots(board);
  const there = computed(() => boardLotNamed(lots.lots.value, toValue(lot)));
  /** The agent of the post (empty: the board declares none). */
  const steward = computed(() => talk.value?.steward ?? "");
  const stewardName = computed(() => talk.value?.steward_name || steward.value);
  const state = computed(() => there.value?.state ?? "open");
  /** The lot exists and is not open: its conversation is read, nothing more is said to it. A lot unknown is a notice (`unknown`). */
  const locked = computed(() => state.value !== "open");
  /** The board has no such lot (the brick answers 404): a notice, not a reading that never ends. Not while the board's read still has it: a lot
   *  renamed is refused under its former name before the board is read anew (card 665). */
  const unknown = computed(() => !there.value && (read.error.value as { statusCode?: number } | undefined)?.statusCode === 404);

  const conversations = computed(() => talk.value?.conversations ?? []);
  const tally = computed(() => {
    const open = conversations.value.filter((c) => !c.archived);
    return { open: open.length, yours: locked.value ? 0 : open.filter((c) => c.current?.awaits).length };
  });
  const choice = useSessionChoice(() => conversations.value.map((c) => ({ ...c, name: c.key })));
  const selected = choice.selected;
  const row = computed(() => conversations.value.find((c) => c.key === selected.value));
  const archived = ref(false);
  watch(archived, (on) => { if (!on && row.value?.archived) choice.reset(); });
  watch([() => toValue(board), () => toValue(lot), state], () => choice.reset());

  const tell = async (text: string): Promise<void> => {
    const to = choice.fresh.value ? { new: true } : row.value ? { conversation: row.value.name } : {};
    await api.lotTell(toValue(board), toValue(lot), text, to);
    await read.refresh();
    choice.born();
  };
  const closing = useAct();
  /** A conversation closed by its outcome: the one read gives way to the next, unless the archived ones are shown. The core refuses it while it works. */
  const close = (key: string, outcome: "done" | "dropped") => closing.run(async () => {
    const shown = selected.value === key;
    await api.closeSteward(key, outcome);
    if (shown && archived.value) choice.pick(key);
    else if (shown) choice.reset();
    await read.refresh();
  });
  return {
    reopen: () => lots.reopen(toValue(lot)), busy: lots.acting.busy, unknown, loaded: computed(() => !!talk.value), steward, stewardName, state, locked,
    conversations, tally, selected, archived, closing, close, tell,
    fresh: choice.fresh, begin: choice.begin, pick: choice.pick,
    session: computed(() => choice.session.value ?? null), closed: computed(() => !!row.value?.archived),
  };
}
