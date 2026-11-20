// What watches a board, as its page draws it: its stewards (the guard's task stewards, each state's stage steward, the archivist: what the
// brick says, GET /boards/{id}/stewards, read again and again, the ledger alone, and not at all while its definition is unreadable), the
// panel that shows one (its key, or `routine:<id>` for a routine, which has no entry; its view, activity or conversation; the keeper chosen,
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

  // A post switched off or on: the answer is what watches the board now, and takes the place of what was read.
  const switching = useAct();
  const switchSteward = (post: string, on: boolean) => switching.run(async () => { read.data.value = await api.switchSteward(toValue(board), post, on); });

  const shown = ref("");   // the key of the entry whose panel is open, or `routine:<id>`; "": closed
  const view = ref<BoardStewardsView>("activity");
  const keeperName = ref("");   // the keeper chosen (its name); "": the one at work, else the one that failed, else the first
  const drafts = ref<Record<string, string>>({});   // the message being typed, by keeper
  const current = computed(() => stewards.value.find((m) => m.id === shown.value));
  const routine = computed(() => (shown.value.startsWith(ROUTINE) ? shown.value.slice(ROUTINE.length) : ""));
  const open = computed({
    get: () => !!shown.value,
    set: (v: boolean) => { if (!v) { shown.value = ""; keeperName.value = ""; view.value = "activity"; drafts.value = {}; } },
  });
  /** Open the panel on an entry, on its activity, with a keeper chosen if one is named. */
  const show = (key: string, by = "") => { shown.value = key; keeperName.value = by; view.value = "activity"; };
  /** A tile's keeper: the task steward's panel with that keeper chosen, its queue filtered and its conversation the one to open. */
  const keeper = (_card: number, by: string) => show("watch", by);
  /** A keeper chosen, or chosen again to let the filter go. */
  const choose = (name: string) => { keeperName.value = keeperName.value === name ? "" : name; };

  const target = computed<BoardKeeper | undefined>(() => (current.value ? boardKeeperShown(current.value, keeperName.value) : undefined));
  const session = computed(() => (target.value?.session ? { id: target.value.session, name: target.value.name } : null));
  const message = computed({ get: () => drafts.value[target.value?.name ?? ""] ?? "", set: (v: string) => { drafts.value = { ...drafts.value, [target.value?.name ?? ""]: v }; } });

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
  /** Say the message to the session of the keeper; false when it has none (not born) or nothing is written. */
  const say = async (): Promise<boolean> => {
    if (!session.value || !message.value.trim()) return false;
    if (!(await saying.run(() => api.say(session.value!.id, message.value)))) return false;
    message.value = "";
    await conversation.refresh();
    return true;
  };
  return { stewards, switching, switchSteward, ready: read.ready, shown, view, keeperName, open, current, routine, show, keeper, choose, target, session, run, message, saying, talk, chat, say };
}
