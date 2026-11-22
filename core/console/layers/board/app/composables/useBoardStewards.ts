// What watches a board, as its page draws it: its stewards (the guard's task stewards, each state's stage steward, the archivist: what the
// brick says, GET /boards/{id}/stewards, read again and again, the ledger alone, and not at all while its definition is unreadable), the
// board's watch the tiles badge (taken from the same read), the panel that shows one (its key, or `routine:<id>` for a routine, which has no entry; its view, activity or conversation; the keeper chosen,
// which filters its queue and is the one talked to), what the keeper at work is doing (the last step of its run, read when its runs change),
// and the conversation with that keeper, read while it is shown (`useBoardSessionChat`) and said to by id, the message being typed kept for
// each keeper. Nothing is computed here: who is in charge, which card is next and when are the brick's.
import type { BoardKeeper, BoardStewards, BoardStewardState, BoardStewardsView } from "../utils/boardStewards";

const ROUTINE = "routine:";

/** `board`: the board's id; `problem`: whether its definition is unreadable (it has no stewards to read then). */
export function useBoardStewards(board: MaybeRefOrGetter<string>, problem: () => boolean) {
  const api = useBoardsApi();
  const read = usePolledRead<BoardStewards | null>(() => `board-stewards-${toValue(board)}`, () => (problem() ? Promise.resolve(null) : api.stewards(toValue(board))), { watch: [() => problem()] });
  const stewards = computed<BoardStewardState[]>(() => read.data.value?.stewards ?? []);
  /** Its watch (who keeps which stalled card, at which try), what the tiles badge: from this read, none read apart (ADR 0040). */
  const watch = computed(() => boardWatchOf(read.data.value));
  const watchedByCard = computed(() => boardWatchByCard(watch.value));
  /** The agents with a session at work for the board (`Stewards.at_work`); null while the board is not read, which says nothing of anyone. */
  const atWork = computed<string[] | null>(() => read.data.value?.at_work ?? null);

  // A post switched off or on: the answer is what watches the board now, and takes the place of what was read.
  const switching = useAct();
  const relieving = useAct();
  const asking = ref<"" | "relieve" | "suspend" | "resume">("");   // the confirmation open over the panel: its menu's relief, suspension or resumption
  const reason = ref("");   // the Director's why of a relief, required by the brick
  const relieveName = ref("");   // the keeper to relieve, among a task steward's
  const relieved = ref<{ keeper: string; at: string; from: string; reason: string } | null>(null);   // the last relief, said in « Maintenant » until the panel closes
  const switchSteward = async (post: string, on: boolean) => {
    const done = await switching.run(async () => { read.data.value = await api.switchSteward(toValue(board), post, on); });
    if (done) asking.value = "";
    return done;
  };

  const shown = ref("");   // the key of the entry whose panel is open, or `routine:<id>`; "": closed
  const view = ref<BoardStewardsView>("activity");
  const keeperName = ref("");   // the keeper chosen (its name); "": the one at work, else the one that failed, else the first
  const drafts = ref<Record<string, string>>({});   // the message being typed, by keeper
  const attached = ref<Record<string, File[]>>({});   // the files that go with it, by keeper
  const current = computed(() => stewards.value.find((m) => m.id === shown.value));
  const routine = computed(() => (shown.value.startsWith(ROUTINE) ? shown.value.slice(ROUTINE.length) : ""));
  const open = computed({
    get: () => !!shown.value,
    set: (v: boolean) => { if (!v) { shown.value = ""; keeperName.value = ""; view.value = "activity"; drafts.value = {}; attached.value = {}; asking.value = ""; reason.value = ""; relieved.value = null; } },
  });
  /** Open the panel on an entry, on its activity, with a keeper chosen if one is named. */
  const show = (key: string, by = "") => { shown.value = key; keeperName.value = by; view.value = "activity"; };
  /** A tile's keeper: the panel of the post whose agent is named `by` (a stage steward's, found among what the brick already paired, the name never cut here), the task steward's by default, with that keeper chosen, its queue filtered and its conversation the one to open. */
  const keeper = (_card: number, by: string) => show(stewards.value.find((m) => m.agents.some((a) => a.name === by))?.id ?? "watch", by);
  /** A keeper chosen, or chosen again to let the filter go. */
  const choose = (name: string) => { keeperName.value = keeperName.value === name ? "" : name; };

  const target = computed<BoardKeeper | undefined>(() => (current.value ? boardKeeperShown(current.value, keeperName.value) : undefined));
  const session = computed(() => (target.value?.session ? { id: target.value.session, name: target.value.name } : null));
  const files = computed({ get: () => attached.value[target.value?.name ?? ""] ?? [], set: (v: File[]) => { attached.value = { ...attached.value, [target.value?.name ?? ""]: v }; } });
  const message = computed({ get: () => drafts.value[target.value?.name ?? ""] ?? "", set: (v: string) => { drafts.value = { ...drafts.value, [target.value?.name ?? ""]: v }; } });

  /** Open a confirmation of the menu; a relief starts with the keeper shown and no reason, and no confirmation keeps the failure of another. */
  const ask = (what: "relieve" | "suspend" | "resume") => {
    switching.failure.value = ""; relieving.failure.value = "";
    if (what === "relieve") { reason.value = ""; relieveName.value = target.value?.name ?? ""; }
    asking.value = what;
  };
  /** Relieve the keeper chosen; the brick refuses it (WORKING, OFF, no reason) in its own words, shown as the failure. Its new session is read at once, the former one archived. */
  const relieve = async (): Promise<boolean> => {
    const e = current.value;
    if (!e || !reason.value.trim()) return false;
    const name = relieveName.value, why = reason.value.trim();
    const former = e.agents.find((a) => a.name === name)?.current?.name ?? "";
    if (!(await relieving.run(async () => { await api.relieveSteward(toValue(board), e.id, why, name); await read.refresh(); }))) return false;
    relieved.value = { keeper: name, at: new Date().toISOString(), from: former, reason: why };
    if (e.kind === "task") keeperName.value = name;
    asking.value = ""; reason.value = "";
    return true;
  };

  // What the keeper at work is doing: its session with the last step of its latest run, read when its runs change (its status or what it last
  // said, as the stewards say it), never on a timer. A keeper at rest has nothing to read.
  const live = computed(() => (current.value?.status !== "off" && (target.value?.status === "running" || target.value?.status === "failed") ? target.value : undefined));
  const signature = computed(() => (live.value ? `${live.value.session}:${live.value.status}:${live.value.last_said}` : ""));
  const runRead = usePolledRead(() => `board-stewards-run-${signature.value}`, () => (live.value?.session ? api.stewardRun(live.value.session) : Promise.resolve(null)), { when: () => false });
  const run = computed(() => (signature.value ? runRead.data.value ?? null : null));

  // The conversation: with the session of the keeper talked to, read while it is shown, said to by its id.
  const saying = useAct();
  const { read: conversation, chat } = useBoardSessionChat(computed(() => (view.value === "talk" ? session.value?.id ?? "" : "")), "board-stewards");
  /** Show the conversation, if there is someone to talk to. */
  const talk = () => { if (session.value) view.value = "talk"; };
  /** Say the message to the session of the keeper; false when it has none (not born) or nothing is written (files alone are a message). */
  const say = async (): Promise<boolean> => {
    if (!session.value || (!message.value.trim() && !files.value.length)) return false;
    if (!(await saying.run(async () => api.say(session.value!.id, message.value, await Promise.all(files.value.map(toUpload)))))) return false;
    message.value = ""; files.value = [];
    await conversation.refresh();
    return true;
  };
  return { stewards, watch, watchedByCard, atWork, switching, switchSteward, relieving, asking, reason, relieveName, relieved, ask, relieve, ready: read.ready, shown, view, keeperName, open, current, routine, show, keeper, choose, target, session, run, message, files, saying, talk, chat, say };
}
