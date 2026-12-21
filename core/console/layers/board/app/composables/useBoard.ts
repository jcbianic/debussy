// An open board, on its cards: its read and its cards in its columns (both light, neither reads a file: read again and again),
// the form of a new card (or, on a board without a card type, of a type asked of its steward), the arming dialog (the issues of one of its
// groups, read on GitHub when it opens, never polled), its capacity held against its cards (who works, who waits) and what waits, whatever the reason, and what waits for the Director (each read apart, whatever its search or its agent) and its figures (cost, delivery: read apart, on a slow tick) and set a card at a time,
// and its acts (put a card on it, arm one from an issue, relaunch one (never move one: its handler does, ADR 0065), speak to its steward from the rail or its panel),
// its routines (read apart, run now, switched off or on). The board's cards page speaks to the gateway only through here; its configuration, through useBoardConfig; the steward's
// conversation, through useBoardSteward. Its own words (name, description, icon, colour) are changed from a dialog it holds the form of.
export function useBoard(id: Ref<string>, search: Ref<string> = ref(""), agent: Ref<string> = ref(""), lot: Ref<string> = ref("")) {
  const tongue = useTongue();
  const api = useBoardsApi();
  const boards = useBoardList();   // the sidebar reads the same list: a pause shows there at once
  const detail = usePolledRead(() => `board-${id.value}`, () => api.detail(id.value), { watch: [id] });
  // `search` narrows the cards to those that match it (the brick finds them), `agent` to those that agent serves (the same ones its number counts);
  // a new text, agent or lot reads them again (`lot`: the cards that lot carries, card 584).
  const cards = usePolledRead(() => `board-cards-${id.value}`, () => api.cards(id.value, search.value, agent.value, lot.value), { watch: [id, search, agent, lot] });
  // What waits, whatever the reason, is the brick's reading of every card of the board: the search narrows the cards, never this.
  const waited = usePolledRead(() => `board-waiting-${id.value}`, () => api.waiting(id.value), { watch: [id] });
  // What waits for the Director, and its tally, is the brick's too, whatever the search or the agent: the sidebar's figure for this board.
  const owed = usePolledRead(() => `board-awaiting-${id.value}`, () => api.awaiting(id.value), { watch: [id] });
  // Its figures change slowly and cost an aggregate of the ledger: a read of their own on a slow tick, not the cards' tick, not `refresh`;
  // in the browser, asked once what the page awaits has answered: each read costs the gateway Python compute, and concurrent reads add up (the GIL): they would hold the page back.
  const awaited = () => Promise.all([detail.ready, cards.ready, waited.ready, owed.ready]);
  const statted = usePolledRead(() => `board-stats-${id.value}`, async () => { if (!import.meta.server) await awaited(); return api.stats(id.value); }, { watch: [id], ms: 60_000 });
  const stats = computed<BoardStats | null>(() => statted.data.value ?? null);
  const { data, error } = detail;
  const refresh = () => Promise.all([detail.refresh(), cards.refresh(), waited.refresh(), owed.refresh()]);

  // Its routines read apart from the cards (useBoardRoutines: the configuration page reads them the same way).
  const routined = useBoardRoutines(id, detail.data, detail.ready);
  const routines = routined.routines;
  const routining = useAct();
  /** A routine's card opened now, whatever holds it back: the board's cards and its routines read again. */
  const runRoutine = (routine: string) => routining.run(async () => { await api.runRoutine(id.value, routine); await Promise.all([refresh(), routined.refresh()]); });
  /** A routine switched on or off on this machine: its routines read again. */
  const switchRoutine = (routine: string, on: boolean) => routining.run(async () => { await api.switchRoutine(id.value, routine, on); await routined.refresh(); });

  /** Whether its cards were read once: until then, the page says so in their place (it is drawn before its reads answer). */
  const cardsRead = computed(() => cards.data.value != null);
  const columns = computed(() => cards.data.value?.columns ?? []);
  const strays = computed(() => cards.data.value?.strays ?? []);
  const splits = computed(() => cards.data.value?.splits ?? []);
  const count = computed(() => cards.data.value?.total ?? 0);
  /** The cards not at an end of the board, whatever is searched: the badge by its title. */
  const openCards = computed(() => cards.data.value?.open ?? 0);
  const turns = computed(() => cards.data.value?.turns ?? { capacity: 0, active: [], queue: [], paused: false });
  const stateLines = computed(() => cards.data.value?.state_lines ?? {});
  /** The cards of the board that wait for the Director, by number: their place in the board's capacity is drawn with a ring. */
  const awaiting = computed(() => (owed.data.value?.cards ?? []).map((a) => a.card.id));
  /** What waits for the Director as the first answer said it, kept while the page is open (card 532: what is drawn does not move without the Director's gesture); the pills and rings above follow the live read, and announce the new ones. Another board pins again. */
  let frozen: { board: string; cards: number[] } | null = null;
  const pinned = computed(() => {
    const read = owed.data.value;
    if (read && frozen?.board !== id.value) frozen = { board: id.value, cards: read.cards.map((a) => a.card.id) };
    return frozen?.board === id.value ? frozen.cards : [];
  });
  /** The board's tally of what waits for the Director (none: nothing waits), the header's pill. */
  const toDecide = computed<BoardAwaitingTally | null>(() => owed.data.value?.boards[id.value] ?? null);
  /** The card that has awaited a verdict longest, which the brick names (the one the header's pill leads to). */
  const longest = computed(() => owed.data.value?.cards.find((a) => a.card.id === toDecide.value?.verdict)?.card);
  const waiting = computed(() => boardWaitingFold(waited.data.value, !!waited.error.value, tongue.value));
  const capacitating = useAct();
  /** The board's capacity set to `value` (0: no limit), a card more or less: the cards read again; a refusal is in `capacitating.failure`. */
  const setCapacity = (value: number) => capacitating.run(async () => { await api.capacity(id.value, value); await refresh(); });
  /** The board paused or resumed (no state named): the cards and the boards' list (the sidebar's) read again; its capacity is as it was; a refusal is in `capacitating.failure`. */
  const setBoardPause = (paused: boolean) => capacitating.run(async () => { await api.pause(id.value, "", paused); await Promise.all([refresh(), boards.refresh()]); });
  /** The capacity of one of the board's states set to `value` (0: no limit): the cards read again; a refusal is in `capacitating.failure`. */
  const setStateCapacity = (state: string, value: number) => capacitating.run(async () => { await api.capacity(id.value, value, state); await refresh(); });
  /** One of the board's states paused or resumed: the cards read again; a refusal is in `capacitating.failure`. */
  const setStatePause = (state: string, paused: boolean) => capacitating.run(async () => { await api.pause(id.value, state, paused); await refresh(); });
  /** One of the board's presets applied (ADR 0053): the board and its cards read again, and the boards' list; a refusal is in `capacitating.failure`. */
  const applyPreset = (name: string) => capacitating.run(async () => { await api.applyPreset(id.value, name); await Promise.all([refresh(), boards.refresh()]); });
  const adding = useAct();
  const relaunching = useAct();
  const lotting = useAct();
  const newCard = ref(emptyNewBoardCard());
  const open = ref(false);
  const arming = ref(emptyBoardArming());
  const armOpen = ref(false);
  const armable = ref<BoardArmable | null>(null);
  const reading = useAct();
  const armed = useAct();
  const newType = ref(emptyNewBoardType());
  const typing = ref(false);
  const asking = useAct();
  const looking = ref(false);
  const look = ref<BoardLook>({ name: "", description: "", icon: "", color: "" });
  const describing = useAct();
  /** The form opened on the board's words as they are now. */
  const editLook = () => { if (data.value) { look.value = boardLookOf(data.value.board); looking.value = true; } };
  /** The form's words written in the board's file: the dialog closes; the board and the boards' list (the sidebar's) are read again; a refusal is in `describing.failure`. */
  const describe = () => describing.run(async () => { await api.describe(id.value, toBoardLookRequest(look.value)); looking.value = false; await Promise.all([detail.refresh(), boards.refresh()]); });

  /** The form's card put on the board: the dialog closes and the form empties. */
  const addCard = () => adding.run(async () => { await api.addCard(id.value, newCard.value); open.value = false; newCard.value = emptyNewBoardCard(); await refresh(); });
  /** A card's handler asked where it is (started when it has none); a refusal (the pause) is in `relaunching.failure`. */
  /** A card put in a lot of the board, or out of any (`to` empty): its pip and the lot's count move together, as both are read again; a refusal is in `lotting.failure`. */
  const setLot = (card: number, to: string) => lotting.run(async () => { await api.setLot(card, to); await refresh(); });
  const relaunch = (card: number) => relaunching.run(async () => { await api.relaunch(card); await refresh(); });
  /** The issues of the form's group, from the module Git's minute of memory when the dialog opens or its group changes, read anew on
   * GitHub on « Relire » (`fresh`). A read for a group the form has left since is dropped. */
  const readIssues = (fresh = false) => reading.run(async () => {
    const group = arming.value.group;
    const found = await api.issues(id.value, group, fresh);
    if (group === arming.value.group) armable.value = found;
  });
  watch(armOpen, (opened) => { if (opened) void readIssues(); });
  watch(() => arming.value.group, () => { armable.value = null; if (armOpen.value) void readIssues(); });
  /** The issue chosen armed into a card of the board: the dialog closes and the form empties. */
  const arm = () => armed.run(async () => { await api.arm(id.value, arming.value); armOpen.value = false; arming.value = emptyBoardArming(); await refresh(); });
  /** The message to the board's steward, which the first one starts; a refusal is thrown to the sender (the conversation's region), which keeps the draft. */
  const tell = async (text: string, files: File[], talk?: BoardTalk) => {
    await api.tell(id.value, text, talk, await Promise.all(files.map(toUpload)));
    await detail.refresh();
  };

  /** The form's type asked of the board's steward; the page goes to the steward's session, where it writes it with the Director. */
  const askType = () => asking.run(async () => {
    const told = await api.askType(id.value, toBoardTypeRequest(newType.value), newType.value.files);
    typing.value = false;
    newType.value = emptyNewBoardType();
    await navigateTo(sessionPath({ id: told.session }));
  });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = Promise.all([awaited(), routined.ready]).then(() => undefined);
  return {
    ready, refresh, setLot, lotting, data, error, cardsRead, routines, routining, runRoutine, switchRoutine, columns, strays, splits, count, openCards, turns, awaiting, pinned, toDecide, longest, stats, waiting, capacitating, setCapacity, setBoardPause, applyPreset, stateLines, setStateCapacity, setStatePause, relaunching, relaunch, newCard, open, adding, addCard, arming, armOpen, armable, reading,
    readIssues, armed, arm, tell, newType, typing, asking, askType, looking, look, describing, editLook, describe,
  };
}
