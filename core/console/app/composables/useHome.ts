import type { InjectionKey } from "vue";
import { homeBand, homeCanClose, homeCanReply, homeOpensInPanel, homeBoardLines, homeCardThreads, homeDirectThreads, homeGroups, homeHealth, homeMadeBoards, homeThreadCounts, homeThreadGroups, homeThreadView, homeThreadBoards, homeThreads, THREAD_TYPES, type HomeFailed, type HomeFilter, type HomeHealth, type HomeSource, type HomeThread, type HomeThreadGroup, type HomeThreadView, type HomeRead, type HomeReads, type HomeScope, type ThreadAct, type ThreadType } from "../utils/home";
import type { AskReply } from "../utils/receipt";
import type { Schemas } from "../utils/gateway.gen";

const HOME: InjectionKey<HomeReads> = Symbol("home");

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
  // A board with a line holds its waiting cards there; the cards of any other (the instance's own board, a post's) stay in groups until they are
  // threads, and so do all of them while the lines are not read. The cards of the own board and of the post boards are threads once their board is
  // read; if that read failed they stay in a group, never lost.
  const threadBoards = computed(() => homeThreadBoards(reads.boards.value));
  const cardReads = computed(() => reads.cardThreads?.value);
  const threaded = computed(() => new Set((cardReads.value ?? []).filter((r) => !r.failed).map((r) => r.board)));
  const groups = computed(() => homeGroups((reads.cards.value ?? []).filter((a) => !lined.value.has(a.card.board) && !threaded.value.has(a.card.board)), looks.value));
  const boardLines = computed(() => homeBoardLines(reads.lines?.value ?? [], looks.value, reads.cards.value ?? []));
  const unfolded = ref<string[]>([]);
  const unfold = (board: string) => { unfolded.value = unfolded.value.includes(board) ? unfolded.value.filter((b) => b !== board) : [...unfolded.value, board]; };
  const resumeBoard = async (board: string) => { await reads.resumeBoard?.(board); };
  const now = useNow();
  const cardsLoading = computed(() => threadBoards.value.length > 0 && !cardReads.value);
  const notices = computed<HomeSource[]>(() => [
    ...(reads.conversationsError.value ? ["conversations" as const] : []),
    ...((cardReads.value ?? []).some((r) => r.failed && threadBoards.value.find((b) => b.id === r.board)?.is_self) ? ["learnings" as const] : []),
    ...((cardReads.value ?? []).some((r) => r.failed && !threadBoards.value.find((b) => b.id === r.board)?.is_self) ? ["requests" as const] : []),
  ]);
  const threadsRead = computed<HomeRead>(() => (notices.value.length ? "failed" : reads.conversations.value && !cardsLoading.value ? "ok" : "loading"));
  // What is drawn of the threads is made again at each second, for their ages, and kept where it says the same (`keepSame`): a tick draws again the
  // rows whose age it moved, and those alone, never the list, on a page at rest or being left.
  const threads = computed<HomeThread[]>((before) => keepSame(before, [...homeThreads(reads.conversations.value ?? [], now.value), ...homeDirectThreads(reads.direct?.value ?? [], now.value), ...homeCardThreads(cardReads.value ?? [], threadBoards.value, reads.cards.value ?? [], now.value)]));
  const cardsWaiting = computed(() => (reads.cards.value ?? []).filter((a) => !threaded.value.has(a.card.board)).length);
  const counts = computed<Record<HomeFilter, number>>((before) => keepSame(before, homeThreadCounts(threads.value, cardsWaiting.value)));
  const total = computed(() => counts.value.hand + items.value.length);
  /** What the title says: the Director's hand, the number of the sidebar and of its tile, then the instance's notices apart. */
  const title = computed(() => [counts.value.hand ? t("shell.home.yours", { n: counts.value.hand }) : "", items.value.length ? t("shell.home.notices", { n: items.value.length }) : ""].filter(Boolean).join(" · "));
  const calm = computed(() => cards.value === "ok" && attention.value === "ok" && threadsRead.value === "ok" && total.value === 0);
  const scope = ref<HomeScope>("");
  const types = ref<ThreadType[]>([...THREAD_TYPES]);
  const listsCards = computed(() => scope.value === "" || scope.value === "hand");
  // The filters count what the band does: « À vous » lists the boards' cards too.
  const threadView = computed<HomeThreadView & { groups: HomeThreadGroup[] }>((before) => {
    const view = homeThreadView(threads.value, scope.value, types.value);
    const waiting = (reads.cards.value ?? []).filter((a) => !threaded.value.has(a.card.board));
    return keepSame(before, { ...view, counts: counts.value, groups: homeThreadGroups(view.rows, scope.value, waiting, looks.value, now.value, held.hold.value) });
  });
  // A change of filter starts again: nothing held, no refusal kept.
  const held = useThreadHold();
  const failed = ref<HomeFailed | null>(null);
  const drafts = ref<Record<string, string>>({});   // by conversation: a text stays until a send is accepted
  let read = false;   // a conversation is read in the page: the order stands
  const drawnKeys = () => threadView.value.groups.flatMap((g) => g.rows.map((r) => r.key));
  const reading = (on: boolean) => { read = on; if (on) held.freeze(drawnKeys()); else held.thaw(); };
  watch([scope, types], () => { held.thaw(); if (read) held.freeze(drawnKeys()); failed.value = null; });
  /** What an act on `key` needs before the server is asked: the order now drawn, and whether the list draws that row. */
  const drawn = (key: string) => {
    const rows = threadView.value.groups.flatMap((g) => g.rows);
    if (failed.value?.key === key) failed.value = null;
    return { order: rows.map((r) => r.key), row: rows.find((r) => r.key === key), scope: scope.value, types: types.value };
  };
  const hold = (at: ReturnType<typeof drawn>, row: HomeThread) => { if (at.scope === scope.value && at.types === types.value) held.take(at.order, row); };
  const said = (row: HomeThread): HomeThread => ({ ...row, state: "agent", trace: "said", said: "", door: undefined, waiting: undefined, why: undefined });
  // The second click of a double-click lands on what the first put under the pointer. A conversation opened, stepped to, answered or closed moves the page, and a button that closes
  // another may come there: for 600 ms nothing closes. After a closing nothing opens either.
  let shut = -Infinity, slid = -Infinity;
  const just = (at: number) => Math.abs(Date.now() - at) < 600;   // a clock set back holds nothing
  const moved = () => { slid = Date.now(); };
  const folded = ref<string[]>([]);
  const fold = (key: string) => { folded.value = folded.value.includes(key) ? folded.value.filter((k) => k !== key) : [...folded.value, key]; };
  // Where cards are listed (« Tout », « À vous ») the list is reading until they are, and a card read that failed is a notice: it is never taken for « nothing ».
  const listRead = computed<"loading" | "ok">(() => (threadsRead.value === "loading" || (listsCards.value && cards.value === "loading") ? "loading" : "ok"));
  const listNotices = computed<HomeSource[]>(() => [...notices.value, ...(listsCards.value && cards.value === "failed" ? ["cards" as const] : [])]);
  const toggleType = (type: ThreadType) => { types.value = types.value.includes(type) ? types.value.filter((k) => k !== type) : THREAD_TYPES.filter((k) => k === type || types.value.includes(k)); };
  const allTypes = () => { types.value = [...THREAD_TYPES]; };
  /** Whether the page reads it: a card opens on its own page. */
  const openThread = (thread: HomeThread): boolean => {
    if (just(shut)) return false;
    if (homeOpensInPanel(thread)) { moved(); return true; }
    void navigateTo(`/cards/${thread.card}`);
    return false;
  };
  const pageThread = (thread: HomeThread) => { if (thread.card) void navigateTo(`/cards/${thread.card}`); else if (thread.session) void navigateTo(sessionPath({ id: thread.session })); };
  const made = computed(() => reads.fresh?.value ?? null);
  watch(made, (m) => { if (m) { scope.value = ""; types.value = [...THREAD_TYPES]; } });
  const openDemand = () => reads.openDemand?.();
  const setScope = (s: HomeScope) => { scope.value = s; };
  // The health is made of what the header reads, which no page waits for more than a moment: none until its four parts have answered, or failed to.
  const measured = computed(() => (reads.capacity.value || reads.capacityError.value) && (reads.host.value || reads.hostError.value) && reads.quota.value !== undefined && attention.value !== "loading");
  const health = computed<HomeHealth | null>(() => (!measured.value ? null : homeHealth({
    capacity: reads.capacityError.value ? null : reads.capacity.value, host: reads.hostError.value ? null : reads.host.value, quota: reads.quota.value,
    held: reads.upkeep.value ? heldWhy(items.value.find((a) => a.kind === "queue_held")) : null,
  }, tongue.value)));
  // The band. What runs, waits and failed are the threads'. Loading until the cards and the threads are read; a read that failed is not loading, and is never calm.
  const loading = computed(() => cards.value === "loading" || threadsRead.value === "loading");
  const band = computed(() => homeBand({ loading: loading.value, ...counts.value, cards: cardsWaiting.value, calm: calm.value, quota: reads.quota.value }, tongue.value));
  const filter = scope;
  const pick = (key: HomeFilter) => { scope.value = scope.value === key ? "" : key; };
  // A new instance has no board of its own (the posts' boards are the core's) and nothing to attend to; a board list that was not read (or failed) may hide one, so it is never new then. The attention comes after the page: until it does it hides nothing of a new instance, and what it then says to attend to is shown.
  const fresh = computed(() => boardsRead.value === "ok" && lined.value.size === 0 && homeMadeBoards(reads.boards.value).length === 0 && cards.value === "ok" && attention.value !== "failed" && threadsRead.value === "ok" && threads.value.length === 0 && total.value === 0);
  const relaunch = () => reads.relaunch?.();
  const relaunching = computed(() => reads.relaunching?.value ?? false);
  const refusedAt = computed(() => reads.refusedAt?.value ?? "");
  const notify = useNotify();
  const { t } = useI18n();
  const acting = useAct();
  const gateway = useGateway();
  const answered = computed(() => reads.answered?.value ?? []);
  const refused = () => notify.failed(t("shell.home.answers.refused"), acting.failure.value);
  const answer = async (card: number, reply: AskReply) => {
    const key = `card:${card}`;
    const at = drawn(key);
    let got = { told: "", why: "" };
    if (!(await acting.run(async () => { got = await gateway<Schemas["Written"]>(`/api/cards/${card}/journal`, { method: "POST", body: reply }); }))) {
      failed.value = { key, act: "send", why: acting.failure.value };
      return refused();
    }
    if (at.row) { moved(); hold(at, said(at.row)); }
    if (got.told === "held" || (!got.told && got.why)) notify.held(t("shell.home.answers.notTold"), got.why);
    else if (!at.row) notify.said(t("shell.home.answers.sent"));
    await held.during(Promise.resolve(reads.refresh?.()));
  };
  const retell = async (card: number, line: number) => {
    let said = { name: "", outcome: "", why: "" };
    if (!(await acting.run(async () => { said = await gateway<Schemas["Told"]>(`/api/cards/${card}/journal/${line}/retell`, { method: "POST", body: {} }); }))) return refused();
    if (said.outcome === "held") notify.held(t("shell.home.answers.notTold"), said.why);
    else notify.said(t("shell.home.answers.again", { name: said.name }));
    await reads.refresh?.();
  };
  const DOORS: Record<NonNullable<HomeThread["door"]>["kind"], (d: NonNullable<HomeThread["door"]>, session: string) => string> = {
    talk: (d) => `/api/agents/${d.agent}/conversations`, recruit: (d) => `/api/boards/${d.board}/recruits/${d.agent}/conversations`, steward: (d) => `/api/boards/${d.board}/steward`,
    about: (d) => `/api/agents/${d.about}/discuss`, instance: (_, session) => `/api/sessions/${session}/messages`,
  };
  const draft = (key: string, text: string) => {
    const { [key]: _, ...rest } = drafts.value;
    drafts.value = text ? { ...rest, [key]: text } : rest;
  };
  const canReply = homeCanReply;
  const composing = ref("");
  const compose = (th: HomeThread | null) => { composing.value = th?.key ?? ""; };
  const reply = async (th: HomeThread, text: string): Promise<boolean> => {
    const door = th.door;
    if (!door) return false;
    let got = { outcome: "", why: "" };
    const body = door.kind === "instance" ? { text } : { text, conversation: door.name };
    const at = drawn(th.key);
    if (!(await acting.run(async () => { got = await gateway<{ outcome: string; why: string }>(DOORS[door.kind](door, th.session), { method: "POST", body }); }))) {
      failed.value = { key: th.key, act: "send", why: acting.failure.value };
      return false;
    }
    if (got.outcome === "held") notify.held(t("shell.home.answers.notTold"), got.why);
    draft(th.key, "");
    if (composing.value === th.key) composing.value = "";
    if (at.row) { moved(); hold(at, said(at.row)); }
    await held.during(Promise.resolve(reads.refreshThreads?.()));
    return true;
  };
  const canClose = homeCanClose;
  /** `taken` is told as soon as the server took it, before the lists are read again. */
  const close = async (th: HomeThread, outcome: "done" | "dropped", taken?: () => void): Promise<boolean> => {
    if (just(slid)) return false;
    moved();
    shut = slid;
    const at = drawn(th.key);
    if (!(await acting.run(() => gateway(`/api/assignments/${encodeURIComponent(th.key)}/close`, { method: "POST", body: { outcome } })))) {
      failed.value = { key: th.key, act: "close", why: acting.failure.value };
      return false;
    }
    taken?.();
    if (composing.value === th.key) composing.value = "";
    if (at.row) hold(at, { ...at.row, state: "closed", outcome, trace: "closed", said: "", waiting: undefined });
    await held.during(Promise.resolve(reads.refreshThreads?.()));
    return true;
  };
  const relaunchThread = async (th: HomeThread) => {
    if (!th.card) return compose(th);
    let said = { outcome: "", why: "" };
    if (!(await acting.run(async () => { said = await gateway<{ outcome: string; why: string }>(`/api/cards/${th.card}/relaunch`, { method: "POST" }); }))) return refused();
    if (said.outcome === "held") notify.held(t("shell.home.answers.notTold"), said.why);
    else notify.said(t("shell.home.answers.relaunched"));
    await reads.refreshThreads?.();
  };
  // A card's pull request: its links are read when its menu opens, once (the card's page reads them again; the Home never polls them), the address from the card's deposits.
  const pulls = ref<Record<number, string>>({});
  const readPull = async (card: number) => {
    if (pulls.value[card] !== undefined) return;
    try {
      const { links } = await gateway<Schemas["CardLinks"]>(`/api/cards/${card}/links`);
      const pull = links.find((l) => l.kind === "pull");
      if (!pull) return void (pulls.value = { ...pulls.value, [card]: "" });
      const found = await gateway<Schemas["CardDetail"]>(`/api/cards/${card}`);
      const url = found.groups.flatMap((g) => g.types).flatMap((ty) => ty.versions).flatMap((v) => v.deposits).find((d) => d.id === pull.id)?.url ?? "";
      pulls.value = { ...pulls.value, [card]: url };
    } catch { /* GitHub or the card did not answer: no link now, the next opening reads again */ }
  };
  const openPull = (card: number) => { const url = pulls.value[card]; if (url) void navigateTo(url, { external: true, open: { target: "_blank" } }); };
  const decideThread = (th: HomeThread) => { if (th.card) void navigateTo(`/cards/${th.card}`); };
  const act = (a: ThreadAct) => {
    if (a.act === "answer") return answer(a.card, a.reply);
    if (a.act === "send") return reply(a.thread, a.text);
    if (a.act === "draft") return draft(a.thread.key, a.text);
    if (a.act === "close") return close(a.thread, a.outcome);
    if (a.act === "relaunch") return relaunchThread(a.thread);
    if (a.act === "cancel") return compose(null);
    if (a.act === "decide") return decideThread(a.thread);
    if (a.act === "pull") return openPull(a.thread.card ?? 0);
    if (a.thread.type === "learning" && a.thread.card) return readPull(a.thread.card);
  };
  return { setup: reads.setup, conversation: reads.conversation, arrived: () => reads.arrived?.(), failed, drafts, pointer: held.pointer, hold: held.hold, reading, hand: computed(() => counts.value.hand), openDemand, made, act, canReply, canClose, composing, compose, reply, close, relaunchThread, pulls, readPull, openPull, decideThread, boardsRead, boardLines, unfolded, unfold, resumeBoard, cards, attention, items, groups, total, title, calm, health, relaunch, relaunching, refusedAt, answered, answer, retell, answering: acting.busy, loading, band, filter, pick, fresh, threadsRead, notices, threads, threadView, scope, types, setScope, toggleType, allTypes, openThread, moved, pageThread, folded, fold, listRead, listNotices };
}

const heldWhy = (a: { why?: string } | undefined): string => a?.why ?? "";
