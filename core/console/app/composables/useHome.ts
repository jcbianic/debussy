// What the Home reads, none of it new, and none of it named here: the shell names no brick, so the layout (the composition root) reads what
// the bricks keep (the cards that await the Director, the instance's upkeep, the capacity, the machine, the quota, the boards; the header
// already reads them: one timer each) and provides it (`provideHome`); the Home takes it (`useHome`) and sets it out. A read that failed is
// told apart from one that found nothing: `cards` and `attention` are `loading`, `failed` or `ok`, and nothing waits (`calm`) only when
// both read. The instance's upkeep keeps its last good answer when a later read fails: its failure shows only if it never read.
import type { InjectionKey } from "vue";
import { homeBand, homeBoardLines, homeCardThreads, homeGroups, homeHealth, homeThreadCounts, homeThreadView, homeThreadBoards, homeThreads, THREAD_TYPES, type HomeFilter, type HomeSource, type HomeThread, type HomeRead, type HomeReads, type HomeScope, type ThreadType } from "../utils/home";
import type { AskReply } from "../utils/receipt";
import type { Schemas } from "../utils/gateway.gen";

const HOME: InjectionKey<HomeReads> = Symbol("home");

/** The layout's: what the Home reads, to the pages below it. */
export function provideHome(reads: HomeReads): void {
  provide(HOME, reads);
}

export function useHome(reads: HomeReads | undefined = inject(HOME)) {
  if (!reads) throw new Error("useHome: the layout provides nothing (provideHome)");
  const tongue = useTongue();
  const cards = computed<HomeRead>(() => (reads.cardsError.value ? "failed" : reads.cards.value ? "ok" : "loading"));
  const attention = computed<HomeRead>(() => (reads.upkeep.value ? "ok" : reads.upkeep.value === null ? "failed" : "loading"));
  const items = computed(() => reads.upkeep.value?.attention ?? []);
  const looks = computed(() => reads.boards.value.map((b) => ({ id: b.id, name: b.name, color: b.color, icon: b.icon })));
  const boardsRead = computed<HomeRead>(() => (reads.linesError?.value ? "failed" : reads.lines?.value ? "ok" : "loading"));
  const lined = computed(() => new Set((reads.lines?.value ?? []).map((l) => l.board)));
  // A board with a line holds its waiting cards there; the cards of any other (the instance's own board, a post's) stay in groups until they are threads (card 205, T5), and so do all of them while the lines are not read.
  // The cards of the own board and of the post boards are threads once their board is read; if that read failed they stay in a group, never lost.
  const threadBoards = computed(() => homeThreadBoards(reads.boards.value));
  const cardReads = computed(() => reads.cardThreads?.value);
  const threaded = computed(() => new Set((cardReads.value ?? []).filter((r) => !r.failed && r.listing).map((r) => r.board)));
  const groups = computed(() => homeGroups((reads.cards.value ?? []).filter((a) => !lined.value.has(a.card.board) && !threaded.value.has(a.card.board)), looks.value));
  const boardLines = computed(() => homeBoardLines(reads.lines?.value ?? [], looks.value, reads.cards.value ?? []));
  const unfolded = ref<string[]>([]);
  const unfold = (board: string) => { unfolded.value = unfolded.value.includes(board) ? unfolded.value.filter((b) => b !== board) : [...unfolded.value, board]; };
  const resumeBoard = async (board: string) => { await reads.resumeBoard?.(board); };
  // The threads: the instance's conversations, one per assignment, aged by the clock; whose turn it is is the brick's (`hand`).
  const now = useNow();
  const cardsLoading = computed(() => threadBoards.value.length > 0 && !cardReads.value);
  const notices = computed<HomeSource[]>(() => [
    ...(reads.conversationsError.value ? ["conversations" as const] : []),
    ...((cardReads.value ?? []).some((r) => r.failed && threadBoards.value.find((b) => b.id === r.board)?.is_self) ? ["learnings" as const] : []),
    ...((cardReads.value ?? []).some((r) => r.failed && !threadBoards.value.find((b) => b.id === r.board)?.is_self) ? ["requests" as const] : []),
  ]);
  const threadsRead = computed<HomeRead>(() => (notices.value.length ? "failed" : reads.conversations.value && !cardsLoading.value ? "ok" : "loading"));
  const threads = computed(() => [...homeThreads(reads.conversations.value ?? [], now.value), ...homeCardThreads(cardReads.value ?? [], threadBoards.value, reads.cards.value ?? [], now.value)]);
  // The hand counts the threads at the Director's hand, and the cards that wait and are no thread (a card thread is counted once, as a thread).
  const cardsWaiting = computed(() => (reads.cards.value ?? []).filter((a) => !threaded.value.has(a.card.board)).length);
  const counts = computed(() => homeThreadCounts(threads.value, cardsWaiting.value));
  // What awaits the Director: the cards, what the instance says, and the threads at their hand (one count, the hand's, which the band shows too).
  const total = computed(() => counts.value.hand + items.value.length);
  const calm = computed(() => cards.value === "ok" && attention.value === "ok" && threadsRead.value === "ok" && total.value === 0);
  const scope = ref<HomeScope>("");
  const types = ref<ThreadType[]>([...THREAD_TYPES]);
  const threadView = computed(() => homeThreadView(threads.value, scope.value, types.value));
  const toggleType = (type: ThreadType) => { types.value = types.value.includes(type) ? types.value.filter((k) => k !== type) : THREAD_TYPES.filter((k) => k === type || types.value.includes(k)); };
  const allTypes = () => { types.value = [...THREAD_TYPES]; };
  // A card's thread leads to the card's page (its gestures come in T6); a conversation opens the layout's panel.
  const openThread = (thread: HomeThread) => { if (thread.card) void navigateTo(`/cards/${thread.card}`); else reads.openThread?.(thread); };
  const pageThread = (thread: HomeThread) => { if (thread.card) void navigateTo(`/cards/${thread.card}`); else if (thread.session) void navigateTo(sessionPath({ id: thread.session })); };
  const setScope = (s: HomeScope) => { scope.value = s; };
  const health = computed(() => homeHealth({
    capacity: reads.capacityError.value ? null : reads.capacity.value, host: reads.hostError.value ? null : reads.host.value, quota: reads.quota.value,
    held: reads.upkeep.value ? heldWhy(items.value.find((a) => a.kind === "queue_held")) : null,
  }, tongue.value));
  // The band. What runs, waits and failed are the threads'. Loading until the cards, the attention and the threads are read; a read that failed is not loading, and is never calm.
  const loading = computed(() => cards.value === "loading" || attention.value === "loading" || threadsRead.value === "loading");
  const band = computed(() => homeBand({ loading: loading.value, ...counts.value, calm: calm.value, quota: reads.quota.value }, tongue.value));
  const filter = scope;
  const pick = (key: HomeFilter) => { scope.value = scope.value === key ? "" : key; };
  // A new instance has no board and nothing to attend to; a board list that was not read (or failed) may hide one, so it is never new then.
  const fresh = computed(() => boardsRead.value === "ok" && lined.value.size === 0 && reads.boards.value.length === 0 && cards.value === "ok" && attention.value === "ok" && threadsRead.value === "ok" && threads.value.length === 0 && total.value === 0);
  const relaunch = () => reads.relaunch?.();
  const relaunching = computed(() => reads.relaunching?.value ?? false);
  const refusedAt = computed(() => reads.refusedAt?.value ?? "");
  // The Director's answer where the question is shown, and « Lui redire »: the card's journal and its retell (ADR 0040); a toast says what telling came to, or why not.
  const toast = useToast();
  const { t } = useI18n();
  const acting = useAct();
  const gateway = useGateway();   // with the Director's session (ADR 0027)
  const answered = computed(() => reads.answered?.value ?? []);
  const refused = () => toast.add({ title: t("shell.home.answers.refused"), description: acting.failure.value, color: "error" });
  const answer = async (card: number, reply: AskReply) => {
    let said = { told: "", why: "" };
    if (!(await acting.run(async () => { said = await gateway<Schemas["Written"]>(`/api/cards/${card}/journal`, { method: "POST", body: reply }); }))) return refused();
    toast.add(said.told === "held" || (!said.told && said.why) ? { title: t("shell.home.answers.notTold"), description: said.why } : { title: t("shell.home.answers.sent") });
    await reads.refresh?.();
  };
  const retell = async (card: number, line: number) => {
    let said = { name: "", outcome: "", why: "" };
    if (!(await acting.run(async () => { said = await gateway<Schemas["Told"]>(`/api/cards/${card}/journal/${line}/retell`, { method: "POST", body: {} }); }))) return refused();
    toast.add(said.outcome === "held" ? { title: t("shell.home.answers.notTold"), description: said.why } : { title: t("shell.home.answers.again", { name: said.name }) });
    await reads.refresh?.();
  };
  return { boardsRead, boardLines, unfolded, unfold, resumeBoard, cards, attention, items, groups, total, calm, health, relaunch, relaunching, refusedAt, answered, answer, retell, answering: acting.busy, loading, band, filter, pick, fresh, threadsRead, notices, threadView, scope, types, setScope, toggleType, allTypes, openThread, pageThread, cardsWaiting };
}

/** Why the line is held, as the attention says it (its `why`); « » when it is not held. */
const heldWhy = (a: { why?: string } | undefined): string => a?.why ?? "";
