export function useBoard(id: Ref<string>, search: Ref<string> = ref(""), agent: Ref<string> = ref(""), lot: Ref<string> = ref("")) {
  const tongue = useTongue();
  const api = useBoardsApi();
  const boards = useBoardList();
  const reads = boardReads(api);
  const detail = usePolledRead(...readOf(() => reads.detail(id.value)));
  const cards = usePolledRead(...readOf(() => reads.cards(id.value, search.value, agent.value, lot.value)));
  const waited = usePolledRead(...readOf(() => reads.waiting(id.value)));
  const owed = usePolledRead(...readOf(() => reads.awaiting(id.value)));
  const { data, error } = detail;
  const refresh = () => Promise.all([detail.refresh(), cards.refresh(), waited.refresh(), owed.refresh()]);

  const routined = useBoardRoutines(id, detail.data, detail.ready);
  const routines = routined.routines;
  const routining = useAct();
  const runRoutine = (routine: string) => routining.run(async () => { await api.runRoutine(id.value, routine); await Promise.all([refresh(), routined.refresh()]); });
  const switchRoutine = (routine: string, on: boolean) => routining.run(async () => { await api.switchRoutine(id.value, routine, on); await routined.refresh(); });

  /** Whether its cards were read once: until then, the page says so in their place (it is drawn before its reads answer). */
  const cardsRead = computed(() => cards.data.value != null);
  const columns = computed(() => cards.data.value?.columns ?? []);
  const strays = computed(() => cards.data.value?.strays ?? []);
  const splits = computed(() => cards.data.value?.splits ?? []);
  const count = computed(() => cards.data.value?.total ?? 0);
  const openCards = computed(() => cards.data.value?.open ?? 0);
  const turns = computed(() => cards.data.value?.turns ?? { capacity: 0, active: [], queue: [], paused: false });
  const stateLines = computed(() => cards.data.value?.state_lines ?? {});
  const openByLot = computed(() => cards.data.value?.open_by_lot ?? {});
  const sought = computed(() => cards.data.value?.sought ?? false);
  const awaiting = computed(() => (owed.data.value?.cards ?? []).map((a) => a.card.id));
  const opened = ref("");   // the board that is drawn on what this visit read: its page may be drawn first on answers of before (`readAnswered`)
  watch(id, (board) => { void Promise.all([readAnswered(cards.ready), readAnswered(owed.ready)]).then(() => { opened.value = board; }); }, { immediate: true });
  /** Whether the tiles hold still (TILE_STEADY). */
  const steady = computed(() => opened.value === id.value);
  /** What waits for the Director as he opens the board, kept while the page is open; the pills and rings above follow the live read, and announce the new ones. Another board pins again. */
  let frozen: { board: string; cards: number[] } | null = null;
  const pinned = computed(() => {
    if (frozen?.board === id.value) return frozen.cards;
    if (owed.data.value && steady.value) frozen = { board: id.value, cards: awaiting.value };
    return awaiting.value;
  });
  const toDecide = computed<BoardAwaitingTally | null>(() => owed.data.value?.boards[id.value] ?? null);
  const longest = computed(() => owed.data.value?.cards.find((a) => a.card.id === toDecide.value?.verdict)?.card);
  const waiting = computed(() => boardWaitingFold(waited.data.value, !!waited.error.value, tongue.value));
  const capacitating = useAct();
  const setCapacity = (value: number) => capacitating.run(async () => { await api.capacity(id.value, value); await refresh(); });
  const setBoardPause = (paused: boolean) => capacitating.run(async () => { await api.pause(id.value, "", paused); await Promise.all([refresh(), boards.refresh()]); });
  const setStateCapacity = (state: string, value: number) => capacitating.run(async () => { await api.capacity(id.value, value, state); await refresh(); });
  const setStatePause = (state: string, paused: boolean) => capacitating.run(async () => { await api.pause(id.value, state, paused); await refresh(); });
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
  const editLook = () => { if (data.value) { look.value = boardLookOf(data.value.board); looking.value = true; } };
  const describe = () => describing.run(async () => { await api.describe(id.value, toBoardLookRequest(look.value)); looking.value = false; await Promise.all([detail.refresh(), boards.refresh()]); });

  const addCard = () => adding.run(async () => { await api.addCard(id.value, newCard.value); open.value = false; newCard.value = emptyNewBoardCard(); await refresh(); });
  const setLot = (card: number, to: string) => lotting.run(async () => { await api.setLot(card, to); await refresh(); });
  const relaunch = (card: number) => relaunching.run(async () => { await api.relaunch(card); await refresh(); });
  const readIssues = (fresh = false) => reading.run(async () => {
    const group = arming.value.group;
    const found = await api.issues(id.value, group, fresh);
    if (group === arming.value.group) armable.value = found;
  });
  watch(armOpen, (opened) => { if (opened) void readIssues(); });
  watch(() => arming.value.group, () => { armable.value = null; if (armOpen.value) void readIssues(); });
  const arm = () => armed.run(async () => { await api.arm(id.value, arming.value); armOpen.value = false; arming.value = emptyBoardArming(); await refresh(); });
  const tell = async (text: string, files: File[], talk?: BoardTalk) => {
    await api.tell(id.value, text, talk, await Promise.all(files.map(toUpload)));
    await detail.refresh();
  };

  const lead = useLead();
  const askType = () => asking.run(async () => {
    const go = lead();
    const told = await api.askType(id.value, toBoardTypeRequest(newType.value), newType.value.files);
    typing.value = false;
    newType.value = emptyNewBoardType();
    await go(sessionPath({ id: told.session }));
  });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = Promise.all([detail.ready, cards.ready, waited.ready, owed.ready, routined.ready]).then(() => undefined);
  const begun: Promise<unknown>[] = [];
  /** Told of a read that a section of the page began as it was drawn (its figures): `whole` waits for it too. */
  const asked = (read: Promise<unknown>) => { begun.push(read); };
  const drawn = new Promise<void>((done) => onMounted(done));
  /** Once every read it starts has answered, its sections' too, those a page seen again reads behind its kept answers included (`ready` does
   *  not wait for them): what a read that may come last waits for. */
  const whole = Promise.all([drawn, ...[detail, cards, waited, owed, routined].map((read) => readAnswered(read.ready))]).then(() => Promise.all(begun.map(readAnswered))).then(() => undefined);
  // The figures come last of all when their section was not seen (a folded rail's, a phone's): it finds them as it opens, and does not grow under the reader's eyes.
  let left = false;
  onScopeDispose(() => { left = true; });
  void whole.then(() => { if (!left && data.value && !data.value.board.problem) readAhead([reads.stats(id.value)]); });
  return {
    ready, asked, whole, refresh, setLot, lotting, data, error, cardsRead, routines, routining, runRoutine, switchRoutine, columns, strays, splits, count, openCards, openByLot, sought, turns, awaiting, steady, pinned, toDecide, longest, waiting, capacitating, setCapacity, setBoardPause, applyPreset, stateLines, setStateCapacity, setStatePause, relaunching, relaunch, newCard, open, adding, addCard, arming, armOpen, armable, reading,
    readIssues, armed, arm, tell, newType, typing, asking, askType, looking, look, describing, editLook, describe,
  };
}
