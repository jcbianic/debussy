export function useBoardSteward(detail: Ref<BoardDetail | null | undefined>, reload: () => Promise<unknown>, always = false, read?: Promise<unknown>) {
  const api = useBoardsApi();
  const open = ref(false);
  // What the steward's field starts with, when the panel was opened to say it (a guard asked from the Veille): let go when the panel closes, so that reopening does not bring it back.
  const prefill = ref("");
  watch(open, (o) => { if (!o) prefill.value = ""; });
  const start = (text: string) => { prefill.value = text; open.value = true; };
  /** The key of the conversation picked, not its name: an archived name is used again (ADR 0039). */
  const picked = ref("");
  const fresh = ref(false);
  const archived = ref(false);
  const closing = useAct();

  // The conversations are the thread's: read when it opens (the detail only tallies them), and while it is open.
  const board = computed(() => detail.value?.board.id ?? "");
  const wanted = computed(() => always || open.value);
  const talks = usePolledRead<BoardConversation[] | null>(() => `board-steward-${always ? "kept-" : ""}${board.value}`, () => (wanted.value && board.value ? api.stewardTalks(board.value) : Promise.resolve(null)), { watch: [wanted], when: () => wanted.value });
  const conversations = computed(() => talks.data.value ?? []);
  const shownRow = computed(() => conversations.value.find((c) => c.key === picked.value));
  const session = computed(() => (fresh.value ? null : picked.value ? shownRow.value?.current ?? null : detail.value?.steward ?? null));
  const selected = computed(() => (fresh.value ? "" : picked.value || conversations.value.find((c) => !!c.current && c.current.id === session.value?.id)?.key || ""));
  const walkable = computed(() => boardDrawnConversations(conversations.value, archived.value));
  const tally = computed(() => detail.value?.tally ?? { open: 0, yours: 0 });
  const target = computed<BoardTalk | undefined>(() => (fresh.value ? { new: true } : shownRow.value ? { conversation: shownRow.value.name } : undefined));

  const evolution = useBoardEvolution(detail, open);
  /** The session the region shows: a request's handler in evolution mode, else the conversation shown ("": a new one, or none yet). */
  const shown = computed(() => (evolution.mode.value === "card" ? evolution.session.value : session.value?.id ?? ""));

  const { persona: stewardPersona } = usePersona(() => detail.value?.steward?.owner ?? "", read);
  const pick = (key: string) => { picked.value = key; fresh.value = false; evolution.leave(); };
  const step = (by: number) => {
    const rows = walkable.value;
    const at = rows.findIndex((c) => c.key === selected.value);
    const next = rows[at < 0 ? 0 : Math.min(rows.length - 1, Math.max(0, at + by))];
    if (next) pick(next.key);
  };
  const begin = () => { fresh.value = true; evolution.leave(); };
  const told = async () => {
    if (wanted.value) await talks.refresh();
    if (fresh.value) { picked.value = conversations.value[0]?.key ?? ""; fresh.value = false; }
    // An archived one was shown: what was said reached the open conversation of its name, the one to show now.
    else if (shownRow.value?.archived) picked.value = conversations.value.find((c) => !c.archived && c.name === shownRow.value!.name)?.key ?? picked.value;
  };
  /** A conversation closed by its outcome, `done` or `dropped` (ADR 0092), named by its key (the name is freed by the archiving): it leaves the list,
   *  the Director's view of it leaves the panel if it was shown, and the board is read again. The core refuses it while the conversation works (WORKING). */
  const close = (key: string, outcome: "done" | "dropped") => closing.run(async () => {
    const found = conversations.value.find((c) => c.key === key);
    if (!found) return;
    await api.closeSteward(key, outcome);
    if (picked.value === key) picked.value = "";
    await Promise.all([reload(), talks.refresh()]);
  });
  return { evolution, open, prefill, start, fresh, stewardPersona, conversations, walkable, tally, selected, session, shown, target, archived, closing, pick, step, begin, told, close };
}
