// What watches a board, as its page draws it: its stewards (the guard's task stewards, each state's stage steward, the archivist: what the
// brick says, GET /boards/{id}/stewards, read again and again, the ledger alone, and not at all while its definition is unreadable), the
// panel that shows one (its key, or `routine:<id>` for a routine, which has no entry; its tab; the card to light, which a tile will
// ask), and the conversation with the session of its post, read while it is open (`useBoardSessionChat`) and said to by id. Nothing is
// computed here: who is in charge, which card is next and when are the brick's.
import type { BoardStewards, BoardStewardState, BoardStewardsTab } from "../utils/boardStewards";

const ROUTINE = "routine:";

/** `board`: the board's id; `problem`: whether its definition is unreadable (it has no stewards to read then). */
export function useBoardStewards(board: MaybeRefOrGetter<string>, problem: () => boolean) {
  const api = useBoardsApi();
  const read = usePolledRead<BoardStewards | null>(() => `board-stewards-${toValue(board)}`, () => (problem() ? Promise.resolve(null) : api.stewards(toValue(board))), { watch: [() => problem()] });
  const stewards = computed<BoardStewardState[]>(() => read.data.value?.stewards ?? []);
  /** The agents with a session at work for the board (`Stewards.at_work`); null while the board is not read, which says nothing of anyone. */
  const atWork = computed<string[] | null>(() => read.data.value?.at_work ?? null);

  // A post switched off or on: the answer is what watches the board now, and takes the place of what was read.
  const switching = useAct();
  const switchSteward = (post: string, on: boolean) => switching.run(async () => { read.data.value = await api.switchSteward(toValue(board), post, on); });

  const talking = ref(false);
  const message = ref("");
  const shown = ref("");   // the key of the entry whose panel is open, or `routine:<id>`; "": closed
  const tab = ref<BoardStewardsTab>("overview");
  const keeper = ref("");   // the assignment that keeps the card shown (its name); "": the post's first holder
  const highlight = ref(0);   // a card lit in its Cartes tab; 0: none
  const open = computed({ get: () => !!shown.value, set: (v: boolean) => { if (!v) { shown.value = ""; highlight.value = 0; keeper.value = ""; talking.value = false; message.value = ""; } } });
  const current = computed(() => stewards.value.find((m) => m.id === shown.value));
  const routine = computed(() => (shown.value.startsWith(ROUTINE) ? shown.value.slice(ROUTINE.length) : ""));
  /** Open the panel on an entry, at a tab and, for a card to light, its number. */
  const show = (key: string, at: BoardStewardsTab = "overview", card = 0, by = "") => { shown.value = key; tab.value = at; highlight.value = card; keeper.value = by; talking.value = false; };
  /** A tile's keeper: the panel of the post whose agent is named `by` (a stage steward's, found among what the brick already paired, the
   * name never cut here), the task steward's by default, on its Cartes tab, the card lit, « Converser » on the session of that agent. */
  const keep = (card: number, by: string) => show(stewards.value.find((m) => m.agents.some((a) => a.name === by))?.id ?? "watch", "cards", card, by);

  // The conversation: with the session the post's most recent assignment holds now, read while it is open, said to by its id.
  const saying = useAct();
  const session = computed(() => (current.value?.agents.find((a) => a.name === keeper.value) ?? current.value?.agents[0])?.current ?? null);
  const title = computed(() => `Conversation · ${session.value?.name ?? ""}`);
  const { read: conversation, chat } = useBoardSessionChat(computed(() => (talking.value ? session.value?.id ?? "" : "")), "board-stewards");
  const talk = () => { talking.value = true; };
  /** Say the message to the session of the post; false when it has none (not born) or nothing is written. */
  const say = async (): Promise<boolean> => {
    if (!session.value || !message.value.trim()) return false;
    if (!(await saying.run(() => api.say(session.value!.id, message.value)))) return false;
    message.value = "";
    await conversation.refresh();
    return true;
  };
  return { stewards, atWork, switching, switchSteward, ready: read.ready, shown, tab, highlight, open, current, routine, show, keeper: keep, talking, talk, message, saying, session, title, chat, say };
}
