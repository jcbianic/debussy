// The board's steward as its panel draws it: its conversations (each an assignment: the one shown, a new one begun, the archived ones when
// asked), whether the panel is open, and which session the Session layer's region shows (`shown`: the steward's conversation, or a request's
// handler in evolution mode). The conversation itself, its read, its renaming and what is said in it are the region's. Which conversation a
// message reaches by default is the gateway's rule: nothing is picked until the Director picks one.
/** `detail`: the board as read (its steward and the tally of its conversations); `reload`: reads it again (after a closing); `always`: the
 *  conversations are read whether the panel is open or not (the definition's page, whose rail lists them). */
export function useBoardSteward(detail: Ref<BoardDetail | null | undefined>, reload: () => Promise<unknown>, always = false) {
  const api = useBoardsApi();
  const open = ref(false);
  // What the steward's field starts with, when the panel was opened to say it (a guard asked from the Veille): let go when the panel closes, so that reopening does not bring it back.
  const prefill = ref("");
  watch(open, (o) => { if (!o) prefill.value = ""; });
  const start = (text: string) => { prefill.value = text; open.value = true; };
  const picked = ref("");   // a conversation's name; "": the board's default
  const fresh = ref(false);   // a new conversation being begun
  const archived = ref(false);   // the archived conversations drawn too
  const closing = useAct();

  // The conversations are the thread's: read when it opens (the detail only tallies them), and while it is open.
  const board = computed(() => detail.value?.board.id ?? "");
  const wanted = computed(() => always || open.value);
  // Its key says what it reads: the null a closed panel keeps is not the answer of a page that reads at once (`always`).
  const talks = usePolledRead<BoardConversation[] | null>(() => `board-steward-${always ? "kept-" : ""}${board.value}`, () => (wanted.value && board.value ? api.stewardTalks(board.value) : Promise.resolve(null)), { watch: [wanted], when: () => wanted.value });
  const conversations = computed(() => talks.data.value ?? []);
  const session = computed(() => (fresh.value ? null : picked.value ? conversations.value.find((c) => c.name === picked.value)?.current ?? null : detail.value?.steward ?? null));
  /** The name of the conversation shown ("": a new one, or none yet). */
  const selected = computed(() => (fresh.value ? "" : picked.value || conversations.value.find((c) => !!c.current && c.current.id === session.value?.id)?.name || ""));
  /** The conversations in the order the panel draws them (newest first; the archived ones when asked): what `[` and `]` walk. */
  const walkable = computed(() => boardDrawnConversations(conversations.value, archived.value));
  /** The two counters: the conversations open, and those for the Director (the steward spoke last), as the brick counts them in the detail. */
  const tally = computed(() => detail.value?.tally ?? { open: 0, yours: 0 });
  /** Who a message from the panel is for. */
  const target = computed<BoardTalk | undefined>(() => (fresh.value ? { new: true } : picked.value ? { conversation: picked.value } : undefined));

  const evolution = useBoardEvolution(detail, open);   // a request's handler takes the place of the steward's conversation here
  /** The session the region shows: a request's handler in evolution mode, else the conversation shown ("": a new one, or none yet). */
  const shown = computed(() => (evolution.mode.value === "card" ? evolution.session.value : session.value?.id ?? ""));

  // The default steward's, for the pill and the rail: read once, whether the panel is open or not.
  const { persona: stewardPersona } = usePersona(() => detail.value?.steward?.owner ?? "");
  /** Show a conversation of the board's. */
  const pick = (name: string) => { picked.value = name; fresh.value = false; evolution.leave(); };
  /** Show the conversation `by` rows below the one shown (above when negative), stopping at the ends; with none shown, the first. */
  const step = (by: number) => {
    const rows = walkable.value;
    const at = rows.findIndex((c) => c.name === selected.value);
    const next = rows[at < 0 ? 0 : Math.min(rows.length - 1, Math.max(0, at + by))];
    if (next) pick(next.name);
  };
  /** Begin another one: its first message makes it born. */
  const begin = () => { fresh.value = true; evolution.leave(); };
  /** After a message told from the panel (the board read again): a new conversation, born by it, is the one shown. */
  const told = async () => {
    if (wanted.value) await talks.refresh();   // the conversation the message gave birth to is in the list before the newest is chosen
    if (fresh.value) { picked.value = conversations.value[0]?.name ?? ""; fresh.value = false; }
  };
  /** A conversation closed by its outcome, `done` or `dropped` (ADR 0092), named by its key (the name is freed by the archiving): it leaves the list,
   *  the Director's view of it leaves the panel if it was shown, and the board is read again. The core refuses it while the conversation works (WORKING). */
  const close = (key: string, outcome: "done" | "dropped") => closing.run(async () => {
    const found = conversations.value.find((c) => c.key === key);
    if (!found) return;
    await api.closeSteward(key, outcome);
    if (picked.value === found.name) picked.value = "";
    await Promise.all([reload(), talks.refresh()]);
  });
  return { evolution, open, prefill, start, fresh, stewardPersona, conversations, walkable, tally, selected, session, shown, target, archived, closing, pick, step, begin, told, close };
}
