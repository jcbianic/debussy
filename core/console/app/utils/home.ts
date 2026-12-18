// The Home's presentation, with no Vue or Nuxt at run time (types aside): the cards that await the Director set out by board, the one light that says whether
// Debussy runs, and the band of figures above them. The domain computed what waits (`/cards/awaiting`, the instance's attention) and each level (capacity, machine, quota): this
// only groups, orders groups and takes the worst of the levels already judged. A read that failed is « unknown », never « ok ».
import type { Component, Ref } from "vue";
import type { Schemas } from "./gateway.gen";
import type { Tongue } from "./format.ts";
import { tk, type MessageKey } from "./i18n.ts";
import type { AskReply } from "./receipt.ts";

type Awaiting = Schemas["AwaitingCard"];
type Capacity = Schemas["Capacity"];
type Host = Schemas["HostView"];
/** What the Home reads of the quota: its level, and each window's share (the quota of a harness may say more, the Home does not need it). */
type Quota = { level: Schemas["Quota"]["level"]; reading: { windows: { reset: boolean; used: number }[] } | null };
type Line = Schemas["BoardLine"];
type Conversation = Schemas["Conversation"];

/** How a read stands: not done, failed, or done. */
export type HomeRead = "loading" | "failed" | "ok";
type Reading<T> = Readonly<Ref<T>>;

/** The reads the layout hands over, as the bricks give them. `cards`: undefined until the first read; `upkeep`: null once its read failed. */
export interface HomeReads {
  cards: Reading<Schemas["AwaitingCard"][] | undefined>; cardsError: Reading<unknown>;
  boards: Reading<readonly (Pick<Schemas["BoardView"], "id" | "name" | "color" | "icon"> & Partial<Pick<Schemas["BoardView"], "is_self" | "model" | "states">>)[]>;
  /** The cards of the boards whose cards are threads (`homeThreadBoards`), one read each: undefined until the first read. */
  cardThreads?: Reading<readonly HomeCardRead[] | undefined>;
  upkeep: Reading<Pick<Schemas["UpkeepState"], "attention"> | null | undefined>;
  /** The working boards, one line each (`/cards/stats`): undefined until the first read; `linesError` set when the last read failed. Its act: a board resumed. */
  lines?: Reading<readonly Line[] | undefined>; linesError?: Reading<unknown>; resumeBoard?: (id: string) => Promise<unknown>;
  capacity: Reading<Schemas["Capacity"] | undefined>; capacityError: Reading<unknown>;
  host: Reading<Schemas["HostView"] | undefined>; hostError: Reading<unknown>;
  quota: Reading<Quota | null | undefined>;
  /** The closed quota's relaunch, which the layout owns with the quota (ADR 0094): the act, whether it is under way, and when the last try found the quota still closed ("" none). */
  /** The answers given and not yet resumed (`/cards/awaiting`), and the read of the cards again once one is given or told again. */
  answered?: Reading<Schemas["AnsweredCard"][] | undefined>; refresh?: () => Promise<unknown>;
  /** The instance's conversations (`/instance/conversations`): undefined until the first read; `conversationsError` set when the last read failed. */
  conversations: Reading<readonly Conversation[] | undefined>; conversationsError: Reading<unknown>;
  /** The layout's panel, which a click on a thread opens (the thread read, not its page). */
  openThread?: (thread: HomeThread, from: { scope: HomeScope; types: readonly ThreadType[] }) => void;
  /** The keys of the list as the open panel saw it: the list behind keeps their order while the panel is open; null when it is not. */
  held?: Reading<readonly string[] | null>;
  /** The threads read again once a gesture changed one (a reply, a closing, a relaunch): the conversations, the cards of the threads and the cards that await. */
  refreshThreads?: () => Promise<unknown>;
  /** « + Demande »: the layout's dialog, which the Home's button opens, and the thread its last request made, to mark. */
  openDemand?: () => void; fresh?: Reading<{ session: string; card: number } | null>;
  relaunch?: () => void; relaunching?: Reading<boolean>; refusedAt?: Reading<string>;
  /** The setup region of the instance (ADR 0117): a component the layout hands over, so that the shell names no brick; it takes `mode` and draws nothing when the setup is not open. */
  setup?: Component;
}

/** The board a group is drawn for: its name, tint and icon when the list of boards knows them. */
export interface HomeBoard { id: string; name: string; color: string; icon: string }
export interface HomeGroup { board: HomeBoard; cards: Awaiting[]; late: number }

const at = (a: Awaiting) => Date.parse(a.since) || 0;

/** A working board on its line: the brick's figures, the board's look, and the cards of it that wait (the hand unfolds them). */
export interface HomeBoardLine { board: HomeBoard; line: Line; cards: Awaiting[] }

/** The lines in the order of the list of boards (the bar's), a board the list does not know last and drawn by the name the line gives; each with its board's cards that wait, the longest wait first. Only a presentation: the figures and which board has a line are the brick's. */
export function homeBoardLines(lines: readonly Line[], boards: readonly HomeBoard[], cards: readonly Awaiting[]): HomeBoardLine[] {
  const rank = new Map(boards.map((b, i) => [b.id, i]));
  const known = new Map(boards.map((b) => [b.id, b]));
  return lines
    .map((line) => ({
      board: known.get(line.board) ?? { id: line.board, name: line.board_name || line.board, color: "", icon: "" },
      line,
      cards: cards.filter((a) => a.card.board === line.board).sort((x, y) => at(x) - at(y)),
    }))
    .sort((x, y) => (rank.get(x.board.id) ?? boards.length) - (rank.get(y.board.id) ?? boards.length));
}

/** The cards by board: each group's cards the longest wait first, the groups ordered by their longest wait. Only a presentation: which
 * cards wait, and whether one is late, are the brick's. A board the list does not know is drawn by the name its card carries, else by its id. */
export function homeGroups(cards: readonly Awaiting[], boards: readonly HomeBoard[]): HomeGroup[] {
  const known = new Map(boards.map((b) => [b.id, b]));
  const by = new Map<string, Awaiting[]>();
  for (const a of cards) by.set(a.card.board, [...(by.get(a.card.board) ?? []), a]);
  return [...by]
    .map(([id, list]) => ({
      board: known.get(id) ?? { id, name: list[0]!.card.board_name || id || "Sans board", color: "", icon: "" },
      cards: [...list].sort((x, y) => at(x) - at(y)),
      late: list.filter((a) => a.late).length,
    }))
    .sort((x, y) => at(x.cards[0]!) - at(y.cards[0]!));
}

/** What the Director does on a card that awaits: answer when it asks, rule when it awaits a verdict, look when its handler was stopped for a missing tool. */
export const homeGesture = (a: Pick<Awaiting, "word">, { label }: Tongue): string => label(HOME_GESTURE_WORDS[a.word === "asks" || a.word === "failed" ? a.word : "awaits"]);

/** The gestures of a row of « À toi » (card 563): answer, rule, look, or resume a conversation. The one table of their words. */
export type HomeGestureKind = "asks" | "awaits" | "failed" | "resume";
export const HOME_GESTURE_WORDS: Record<HomeGestureKind, MessageKey> = { asks: tk("shell.home.answer"), awaits: tk("shell.home.decide"), failed: tk("shell.home.look"), resume: tk("shell.home.resume") };
/** The gesture a row waits for: a conversation (no card) is resumed, a card (whatever its type) by its word (one with none awaits a verdict). */
export const homeThreadGesture = (th: Pick<HomeThread, "card" | "word">): HomeGestureKind => (!th.card ? "resume" : th.word === "asks" || th.word === "failed" ? th.word : "awaits");

export type HomeLevel = "ok" | "warn" | "bad" | "unknown";
export interface HomePart { id: "capacity" | "host" | "quota" | "queue"; label: string; level: HomeLevel | "none"; said: string; to: string }
/** `to`: the tab of Observabilité that watches the worst part. */
export interface HomeHealth { level: HomeLevel; headline: string; parts: HomePart[]; to: string }

const RANK: Record<HomeLevel, number> = { ok: 0, unknown: 1, warn: 2, bad: 3 };
const HOST_WORDS: Record<Host["level"], MessageKey> = { ok: tk("shell.home.hostOk"), warn: tk("shell.home.hostWarn"), bad: tk("shell.home.hostBad") };
const QUOTA_WORDS = { ok: tk("shell.home.quotaOk"), warn: tk("shell.home.quotaWarn"), bad: tk("shell.home.quotaBad") } as const;

function capacityPart(c: Capacity | null | undefined, { t }: Tongue): HomePart {
  const base = { id: "capacity", label: t("shell.home.parts.capacity"), to: "/observability/sessions" } as const;
  if (!c) return { ...base, level: "unknown", said: t("shell.home.unreadable") };
  const running = t("shell.home.running", { running: c.running, cap: c.cap });
  const count = c.waiting > 0 ? t("shell.home.waiting", { count: running, n: c.waiting }) : running;
  if (c.budget_held) return { ...base, level: "bad", said: t("shell.home.budget", { count }) };
  if (c.paused) return { ...base, level: "warn", said: t("shell.home.pausedCount", { count }) };
  return { ...base, level: c.running >= c.cap || c.waiting > 0 ? "warn" : "ok", said: count };
}

function hostPart(h: Host | null | undefined, { t, label }: Tongue): HomePart {
  const base = { id: "host", label: t("shell.home.parts.host"), to: "/observability/host" } as const;
  return h ? { ...base, level: h.level, said: label(HOST_WORDS[h.level]) } : { ...base, level: "unknown", said: t("shell.home.unreadable") };
}

/** `quota` null: the read failed; a level `neutral`: nothing measured yet, which is not a failure and judges nothing. */
function quotaPart(q: Quota | null | undefined, { t, label }: Tongue): HomePart {
  const base = { id: "quota", label: t("shell.home.parts.quota"), to: "/observability/quota" } as const;
  if (!q) return { ...base, level: "unknown", said: t("shell.home.unreadable") };
  if (q.level === "neutral") return { ...base, level: "none", said: t("shell.home.quotaNone") };
  return { ...base, level: q.level, said: label(QUOTA_WORDS[q.level]) };
}

/** `held`: why the line of long commands is held, the Director's pause or the machine (the `why` of the instance's attention; « » when it is not); null: that read failed. */
function queuePart(held: string | null, { t }: Tongue): HomePart {
  const base = { id: "queue", label: t("shell.home.parts.queue"), to: "/observability/queue" } as const;
  if (held === null) return { ...base, level: "unknown", said: t("shell.home.unreadable") };
  return held ? { ...base, level: "warn", said: held } : { ...base, level: "ok", said: t("shell.home.queueFree") };
}

/** The one level and its reason: the worst of the parts that judged (bad, warn, unknown, then ok); ok only when every part read and said ok. */
export function homeHealth(i: { capacity: Capacity | null | undefined; host: Host | null | undefined; quota: Quota | null | undefined; held: string | null }, tongue: Tongue): HomeHealth {
  const { t } = tongue;
  const parts = [capacityPart(i.capacity, tongue), hostPart(i.host, tongue), quotaPart(i.quota, tongue), queuePart(i.held, tongue)];
  const judged = parts.filter((p): p is HomePart & { level: HomeLevel } => p.level !== "none");
  const worst = judged.reduce((w, p) => (RANK[p.level] > RANK[w.level] ? p : w), judged[0]!);
  const level = worst.level;
  const why = { part: worst.label.toLowerCase(), said: worst.said };
  const headline = level === "ok" ? t("shell.home.healthOk") : level === "unknown" ? t("shell.home.healthUnknown", why) : level === "bad" ? t("shell.home.healthBad", why) : t("shell.home.healthWarn", why);
  return { level, headline, parts, to: worst.to };
}

/** The four counters of the band, in order: what awaits the Director, what runs, what waits in line, what failed. Each one filters the threads. */
export type HomeFilter = "hand" | "agent" | "queued" | "failed";
/** What the threads are narrowed to: "" is « Tout », a counter of the band, or « Clos » (no counter: a closed thread awaits nothing). */
export type HomeScope = HomeFilter | "" | "closed";
const COUNTERS: readonly { key: HomeFilter; tone: HomeCount["tone"] | ((n: number) => HomeCount["tone"]) }[] = [
  { key: "hand", tone: (n) => (n ? "human" : "") }, { key: "agent", tone: "" }, { key: "queued", tone: "" }, { key: "failed", tone: (n) => (n ? "bad" : "") },
];
/** `n`: null while the reads are not done (no figure, never a zero); `said`: its label; `zero`: a figure of 0, drawn dim (never the calm tick). */
export interface HomeCount { key: HomeFilter; n: number | null; tone: "" | "human" | "bad" | "ok"; zero: boolean; said: string }
/** The gauge: `loading` (not read yet), `unreadable` (the read failed), `none` (nothing measured yet) or `ok` with the figure and the level the brick judged. */
export interface HomeQuota { state: "loading" | "unreadable" | "none" | "ok"; level: "ok" | "warn" | "bad"; pct: number; said: string }
export interface HomeBand { counts: HomeCount[]; calm: boolean; quota: HomeQuota }

const COUNT_WORDS: Record<HomeFilter, MessageKey> = { hand: tk("shell.home.band.hand"), agent: tk("shell.home.band.agent"), queued: tk("shell.home.band.queued"), failed: tk("shell.home.band.failed") };

function bandQuota(q: Quota | null | undefined, { t }: Tongue): HomeQuota {
  const base = { level: "ok", pct: 0 } as const;
  if (q === undefined) return { ...base, state: "loading", said: "–" };
  if (q === null) return { ...base, state: "unreadable", said: t("shell.home.unreadable") };
  // The most used window that did not start again since it was read: its figure is the one that can hold the runs.
  const used = (q.reading?.windows ?? []).filter((w) => !w.reset).map((w) => w.used);
  if (q.level === "neutral" || !used.length) return { ...base, state: "none", said: t("shell.home.quotaNone") };
  const pct = Math.round(Math.max(...used) * 100);
  return { state: "ok", level: q.level, pct, said: `${pct} %` };
}

/** The band: the figures as the Director's reads gave them (the threads' ones are 0 until the threads are read), whether nothing awaits (`calm`, judged by the Home on both reads) and the quota's gauge. Only a presentation. */
export function homeBand(i: { loading: boolean; hand: number; agent: number; queued: number; failed: number; calm: boolean; quota: Quota | null | undefined }, tongue: Tongue): HomeBand {
  const { t, label } = tongue;
  const counts = COUNTERS.map(({ key, tone }): HomeCount => {
    const n = i[key];
    if (i.loading) return { key, n: null, tone: "", zero: false, said: label(COUNT_WORDS[key]) };
    if (key === "hand" && i.calm) return { key, n, tone: "ok", zero: false, said: t("shell.home.band.calm") };
    return { key, n, tone: typeof tone === "function" ? tone(n) : tone, zero: n === 0, said: label(COUNT_WORDS[key]) };
  });
  return { counts, calm: !i.loading && i.calm, quota: bandQuota(i.quota, tongue) };
}


/** What a thread is, as the Director tells them apart: a conversation with an agent, the steward of a board, the steward of the instance, a learning (a card of the instance's own board that makes an agent learn), a request (a card of a post's board). */
/** `card`: a card of a working board shown as a row of « À toi » (card 563); it is no type to filter by, so it is not in `THREAD_TYPES`. */
export type ThreadType = "conversation" | "board" | "instance" | "learning" | "request" | "card";
export const THREAD_TYPES: readonly ThreadType[] = ["conversation", "board", "instance", "learning", "request"];
/** Whose turn it is: the brick's `hand.who`. */
export type ThreadState = Conversation["assignment"]["hand"]["who"];
/** Where a card stands on the course of its board: stage `at` (from 0) of `of`, named `label`. */
export interface HomeStep { at: number; of: number; label: string }
/** How a thread ended, in the words of its source: a card's state end (`success`, `failure`), a conversation's assignment (ADR 0092: `done`, `dropped`). */
export type ThreadOutcome = "success" | "failure" | "done" | "dropped";
/** A thread as a row: `key` (the assignment's, or `card:<n>`), what to call it, where it is held, whose turn it is, since when (`minutes` before the clock given). `session`: the session that is read, "" when there is none yet.
 * A card's thread (T5) has its number in `card` (0 for a conversation), its `step` (null when its state is no stage: the one it was abandoned in) and, closed, its `outcome` (the state's end). */
export interface HomeThread { key: string; type: ThreadType; state: ThreadState; agent: string; title: string; place: string; since: string; minutes: number; session: string; card?: number; step?: HomeStep | null; outcome?: ThreadOutcome | ""; said?: string; late?: boolean; word?: string; why?: string; door?: HomeDoor; waiting?: Schemas["WaitingLine"][] }
/** A gesture on a thread, as its row says it to the Home (T6): the menu's, a reply sent or a question answered, the composer cancelled, and the menu opened (what it needs is read then). */
export type ThreadAct =
  | { act: "relaunch" | "pull" | "decide" | "cancel" | "opened"; thread: HomeThread }
  | { act: "close"; thread: HomeThread; outcome: "done" | "dropped" }
  | { act: "send"; thread: HomeThread; text: string }
  | { act: "answer"; card: number; reply: AskReply };
/** Whether a thread can be replied to in place: a conversation by its door (an instance's subject is spoken to through its session, which must exist), a card by the questions that wait on it. */
/** Whether a thread can be closed by the Director: a conversation that is not closed yet (a card is closed by its board). */
/** Whether a thread opens in the layout's panel: a card's (learning, request) opens its page. The click and the panel's suite read this one rule. */
export const homeOpensInPanel = (th: Pick<HomeThread, "card">): boolean => !th.card;
export const homeCanClose = (th: HomeThread): boolean => !th.card && th.state !== "closed";
export const homeCanReply = (th: HomeThread): boolean => (th.door ? th.door.kind !== "instance" || !!th.session : !!th.waiting?.length);
/** A group of « À toi » (card 563): one working board's cards that await, or « Hors board » (`board` null): the threads at the Director's hand. `oldest`: its longest wait, in minutes. */
export interface HomeHandGroup { key: string; board: HomeBoard | null; rows: HomeThread[]; late: number; oldest: number }

/** The hand by board: each board's cards as rows, the longest wait first (`homeGroups`); « Hors board » the threads' rows in the order given; the groups by their longest wait.
 * Only a presentation: what waits and whether it is late are the brick's. */
export function homeHand(threads: readonly HomeThread[], cards: readonly Awaiting[], boards: readonly HomeBoard[], now: number): HomeHandGroup[] {
  const minutes = (a: Awaiting) => Math.max(0, Math.floor((now - at(a)) / 60_000));
  const groups: HomeHandGroup[] = homeGroups(cards, boards).map((g) => ({
    key: `board:${g.board.id}`, board: g.board, late: g.late, oldest: minutes(g.cards[0]!),
    rows: g.cards.map((a) => ({ key: `card:${a.card.id}`, type: "card", state: "director", agent: "", title: a.card.title, place: "", since: a.since, minutes: minutes(a), session: "", card: a.card.id, late: a.late, word: a.word, why: a.why, ...(a.waiting?.length ? { waiting: a.waiting } : {}) })),
  }));
  if (threads.length) groups.push({ key: "off", board: null, rows: [...threads], late: threads.filter((t) => t.late).length, oldest: Math.max(...threads.map((t) => t.minutes)) });
  return groups.sort((x, y) => y.oldest - x.oldest);
}

/** What a conversation is spoken to by (T6): its kind, the agent it plays (`agent`, an id), the board it is held at, its name and the agent a discussion is about; the layout picks the door of each kind. `said`: what it last said when it is at the Director's hand. */
export interface HomeDoor { kind: Conversation["kind"]; agent: string; board: string; name: string; about: string }

const TYPE_OF: Record<Conversation["kind"], ThreadType> = { talk: "conversation", recruit: "conversation", steward: "board", instance: "instance", about: "instance" };
const DAY = 24 * 60;
const WEEK = 7 * DAY;

/** The conversations as threads, one per assignment (a conversation given twice is one thread), aged on the clock given. Only a presentation: the type is the kind's, the state the brick's `hand`. */
export function homeThreads(conversations: readonly Conversation[], now: number): HomeThread[] {
  const seen = new Set<string>();
  const threads: HomeThread[] = [];
  for (const c of conversations) {
    const a = c.assignment;
    if (seen.has(a.key)) continue;
    seen.add(a.key);
    threads.push({
      key: a.key, type: TYPE_OF[c.kind], state: a.hand.who, agent: a.role_name, title: a.current?.title || a.title || a.label || a.name,
      place: c.kind === "about" ? c.about_name || c.about : c.board_name || c.board, since: a.hand.since,
      minutes: Math.max(0, Math.floor((now - (Date.parse(a.hand.since) || now)) / 60_000)), session: a.current?.id ?? "",
      outcome: a.hand.who === "closed" && (a.outcome === "done" || a.outcome === "dropped") ? a.outcome : "", said: a.hand.said, door: { kind: c.kind, agent: a.role, board: c.board, name: a.name, about: c.about },
    });
  }
  return threads;
}

type CardListing = Schemas["CardListing"];
/** What the Home reads of a board whose cards are threads: its look is `HomeBoard`'s, here its name, whether it is the instance's own, and its states in the order of its course. */
export interface HomeCardBoard { id: string; name: string; is_self: boolean; states: readonly { id: string; label: string; end: "" | "success" | "failure" }[] }
/** One board's cards as read (`GET /cards?board=`): its listing with each card's activity, or `failed` when that read did not answer. */
export interface HomeCardRead { board: string; listing?: CardListing | null; failed: boolean }

// A card's activity word as whose turn it is: the Director's own are `asks` and `awaits` (the awaiting list says it first), `done` is a card in an end state.
const WORD_STATE: Record<string, ThreadState> = {
  asks: "director", awaits: "director", running: "agent", handed: "agent", queued: "queued", failed: "failed", done: "closed",
  paused: "idle", unstarted: "idle", idle: "idle", manual: "idle",
};

/** The cards of the instance's own board and of the post boards as threads: a learning (`learns`), else a request, placed at its board's name. Its state is « à toi » when `/cards/awaiting` lists it, else its activity's word;
 * its stage is its state's place among the board's states that do not end in failure; it is aged from its activity's last fact, and a closed one from the day it entered its state. A source that failed gives none. Only a presentation. */
export function homeCardThreads(reads: readonly HomeCardRead[], boards: readonly HomeCardBoard[], awaiting: readonly Awaiting[], now: number): HomeThread[] {
  const mine = new Set(awaiting.map((a) => a.card.id));
  const waiting = new Map(awaiting.map((a) => [a.card.id, a.waiting]));
  const asked = new Map(awaiting.map((a) => [a.card.id, a]));
  const known = new Map(boards.map((b) => [b.id, b]));
  const threads: HomeThread[] = [];
  for (const read of reads) {
    const board = known.get(read.board);
    if (read.failed || !read.listing || !board) continue;
    const course = board.states.filter((s) => s.end !== "failure");
    for (const c of read.listing.cards) {
      const activity = read.listing.activity[String(c.id)];
      const word = activity?.word ?? "idle";
      const state: ThreadState = mine.has(c.id) ? "director" : (WORD_STATE[word] ?? "idle");
      const at = course.findIndex((s) => s.id === c.state);
      const ended = board.states.find((s) => s.id === c.state)?.end ?? "";
      const since = state === "closed" ? c.state_at : activity?.since || c.state_at || c.created_at;
      const learning = !!c.learns;
      threads.push({
        key: `card:${c.id}`, type: learning ? "learning" : "request", state, agent: learning ? c.learns_name : activity?.handler_name ?? "", title: c.title, place: board.name,
        since, minutes: Math.max(0, Math.floor((now - (Date.parse(since) || now)) / 60_000)), session: "", card: c.id,
        step: at < 0 ? null : { at, of: course.length, label: course[at]!.label }, outcome: state === "closed" ? ended || "success" : "",
        ...(waiting.get(c.id)?.length ? { waiting: waiting.get(c.id) } : {}),
        ...(asked.has(c.id) ? { word: asked.get(c.id)!.word, why: asked.get(c.id)!.why, late: asked.get(c.id)!.late } : {}),
      });
    }
  }
  return threads;
}

// The order of the threads (P10): yours first, then what failed, what works, what waits in line, what rests, what is closed.
const STATE_RANK: Record<ThreadState, number> = { director: 0, failed: 1, agent: 2, queued: 3, idle: 4, closed: 5 };
const SCOPE_STATE: Record<HomeFilter, ThreadState> = { hand: "director", agent: "agent", queued: "queued", failed: "failed" };

/** The figures the band and the filters count: the threads in each state, and the hand, to which the cards that wait add up. */
export function homeThreadCounts(threads: readonly HomeThread[], cards: number): Record<HomeFilter, number> {
  const n = (s: ThreadState) => threads.filter((t) => t.state === s).length;
  return { hand: n("director") + cards, agent: n("agent"), queued: n("queued"), failed: n("failed") };
}

/** Whether a thread is the one a request just made (`+ Demande`): by its session or its card; an empty session or no card is never a match. */
export const homeIsFresh = (th: Pick<HomeThread, "session" | "card">, fresh: { session: string; card: number } | null): boolean =>
  !!fresh && ((!!fresh.session && th.session === fresh.session) || (!!fresh.card && th.card === fresh.card));

/** The hand away from the Home: the cards that wait, as the sidebar counts them (`/cards/counts`), and the conversations at the Director's hand (the same rule as the threads'), which is what the rail and the tab's title say. */
export const homeHandOff = (cards: number, conversations: readonly Conversation[] | undefined, now: number): number => homeThreadCounts(homeThreads(conversations ?? [], now), cards).hand;

export interface HomeThreadView { rows: HomeThread[]; counts: Record<HomeFilter, number>; hiddenClosed: number; typesOff: boolean }

/** What the list shows under a scope and the types kept: the order of P10, « Tout » leaving out what is closed for more than 24 h (counted in `hiddenClosed`, its foot) and « Clos » reaching 7 days; the counts are of every type. */
export function homeThreadView(threads: readonly HomeThread[], scope: HomeScope, types: readonly ThreadType[], held?: readonly string[] | null): HomeThreadView {
  const kept = threads.filter((t) => types.includes(t.type) && (t.state !== "closed" || t.minutes < WEEK));   // a closed thread is kept 7 days; an open one, however old, is still the Director's to see
  const shown = kept.filter((t) => (scope === "" ? t.state !== "closed" || t.minutes < DAY : scope === "closed" ? t.state === "closed" : t.state === SCOPE_STATE[scope]));
  const sorted = [...shown].sort((a, b) => STATE_RANK[a.state] - STATE_RANK[b.state] || (a.state === "closed" ? a.minutes - b.minutes : b.minutes - a.minutes));
  // `held`: the keys of the list as the panel opened on it. Its threads keep that order, whatever state they are in now (a reply or a closing moves none); the arrivals follow, in the order of P10.
  const rows = held ? [...held.flatMap((key) => threads.filter((t) => t.key === key && types.includes(t.type))), ...sorted.filter((t) => !held.includes(t.key))] : sorted;
  const hiddenClosed = scope === "" ? kept.filter((t) => t.state === "closed" && t.minutes >= DAY).length : 0;
  return { rows, counts: homeThreadCounts(threads, 0), hiddenClosed, typesOff: types.length === 0 };
}

/** The words of a thread, as keys carried by data (translated by `useLabel`): its state, its type, and what a scope says when it lists nothing. */
export const THREAD_STATE_WORDS: Record<ThreadState, MessageKey> = {
  director: tk("shell.home.threads.hand"), agent: tk("shell.home.threads.agent"), queued: tk("shell.home.threads.queued"),
  failed: tk("shell.home.threads.failed"), idle: tk("shell.home.threads.idle"), closed: tk("shell.home.threads.closed"),
};
export const THREAD_TYPE_WORDS: Record<ThreadType, MessageKey> = {
  conversation: tk("shell.home.threads.types.conversation"), board: tk("shell.home.threads.types.board"), instance: tk("shell.home.threads.types.instance"),
  learning: tk("shell.home.threads.types.learning"), request: tk("shell.home.threads.types.request"), card: tk("shell.home.threads.types.card"),
};
export const THREAD_EMPTY_WORDS: Record<HomeScope, MessageKey> = {
  "": tk("shell.home.threads.empty.all"), hand: tk("shell.home.threads.empty.hand"), agent: tk("shell.home.threads.empty.agent"), queued: tk("shell.home.threads.empty.queued"),
  failed: tk("shell.home.threads.empty.failed"), closed: tk("shell.home.threads.empty.closed"),
};

/** The sources of the threads: a read that fails is told by its own notice, the others stay shown. */
export type HomeSource = "conversations" | "learnings" | "requests" | "cards";
export const THREAD_NOTICE_WORDS: Record<HomeSource, MessageKey> = {
  conversations: tk("shell.home.threads.notice.conversations"), learnings: tk("shell.home.threads.notice.learnings"), requests: tk("shell.home.threads.notice.requests"), cards: tk("shell.home.threads.notice.cards"),
};
export const THREAD_OUTCOME_WORDS: Record<ThreadOutcome, MessageKey> = {
  success: tk("shell.home.threads.outcome.success"), failure: tk("shell.home.threads.outcome.failure"), done: tk("shell.home.threads.outcome.done"), dropped: tk("shell.home.threads.outcome.dropped"),
};

/** The boards whose cards are threads: the instance's own (learnings) and the post boards (requests), as the list of boards says (`is_self`, `model`); a board that does not read has no state and gives none. */
/** The boards the instance made, the posts' aside: a new instance has none, though the core gave its Instance Steward a board of requests (ADR 0051). */
export const homeMadeBoards = <B extends { model?: string }>(boards: readonly B[]): B[] => boards.filter((b) => b.model !== "poste");

export function homeThreadBoards(boards: readonly { id: string; name: string; is_self?: boolean; model?: string; states?: HomeCardBoard["states"] }[]): HomeCardBoard[] {
  return boards.filter((b) => b.is_self || b.model === "poste").map((b) => ({ id: b.id, name: b.name, is_self: !!b.is_self, states: b.states ?? [] }));
}
