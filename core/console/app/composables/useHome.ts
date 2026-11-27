// What the Home reads, none of it new, and none of it named here: the shell names no brick, so the layout (the composition root) reads what
// the bricks keep (the cards that await the Director, the instance's upkeep, the capacity, the machine, the quota, the boards; the header
// already reads them: one timer each) and provides it (`provideHome`); the Home takes it (`useHome`) and sets it out. A read that failed is
// told apart from one that found nothing: `cards` and `attention` are `loading`, `failed` or `ok`, and nothing waits (`calm`) only when
// both read. The instance's upkeep keeps its last good answer when a later read fails: its failure shows only if it never read.
import type { InjectionKey } from "vue";
import { homeBand, homeBoardLines, homeGroups, homeHealth, type HomeFilter, type HomeRead, type HomeReads } from "../utils/home";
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
  const groups = computed(() => homeGroups((reads.cards.value ?? []).filter((a) => !lined.value.has(a.card.board)), looks.value));
  const boardLines = computed(() => homeBoardLines(reads.lines?.value ?? [], looks.value, reads.cards.value ?? []));
  const unfolded = ref<string[]>([]);
  const unfold = (board: string) => { unfolded.value = unfolded.value.includes(board) ? unfolded.value.filter((b) => b !== board) : [...unfolded.value, board]; };
  const resumeBoard = async (board: string) => { await reads.resumeBoard?.(board); };
  const total = computed(() => (reads.cards.value?.length ?? 0) + items.value.length);
  const calm = computed(() => cards.value === "ok" && attention.value === "ok" && total.value === 0);
  const health = computed(() => homeHealth({
    capacity: reads.capacityError.value ? null : reads.capacity.value, host: reads.hostError.value ? null : reads.host.value, quota: reads.quota.value,
    held: reads.upkeep.value ? heldWhy(items.value.find((a) => a.kind === "queue_held")) : null,
  }, tongue.value));
  // The band. What runs, waits and failed are the threads' (card 205, T4b): 0 until they are read. Loading until the cards and the attention are read; a read that failed is not loading, and is never calm.
  const loading = computed(() => cards.value === "loading" || attention.value === "loading");
  const band = computed(() => homeBand({ loading: loading.value, hand: reads.cards.value?.length ?? 0, agent: 0, queued: 0, failed: 0, calm: calm.value, quota: reads.quota.value }, tongue.value));
  const filter = ref<HomeFilter | "">("");
  const pick = (key: HomeFilter) => { filter.value = filter.value === key ? "" : key; };
  // A new instance has no board and nothing to attend to; a board list that was not read (or failed) may hide one, so it is never new then.
  const fresh = computed(() => boardsRead.value === "ok" && lined.value.size === 0 && reads.boards.value.length === 0 && cards.value === "ok" && attention.value === "ok" && total.value === 0);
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
  return { boardsRead, boardLines, unfolded, unfold, resumeBoard, cards, attention, items, groups, total, calm, health, relaunch, relaunching, refusedAt, answered, answer, retell, answering: acting.busy, loading, band, filter, pick, fresh };
}

/** Why the line is held, as the attention says it (its `why`); « » when it is not held. */
const heldWhy = (a: { why?: string } | undefined): string => a?.why ?? "";
