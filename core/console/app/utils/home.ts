import type { Component, Ref } from "vue";
import type { Schemas } from "./gateway.gen";
import type { Tongue } from "./format.ts";
import { tk, type MessageKey } from "./i18n.ts";
import type { AskReply } from "./receipt.ts";

type Awaiting = Schemas["AwaitingCard"];
type Capacity = Schemas["Capacity"];
type Host = Schemas["HostView"];
type Quota = { level: Schemas["Quota"]["level"]; reading: { windows: { reset: boolean; used: number }[] } | null };
type Line = Schemas["BoardLine"];
type Conversation = Schemas["Conversation"];
type Direct = Schemas["SessionView"];

export type HomeRead = "loading" | "failed" | "ok";
type Reading<T> = Readonly<Ref<T>>;

export interface HomeReads {
  cards: Reading<Schemas["AwaitingCard"][] | undefined>; cardsError: Reading<unknown>;
  boards: Reading<readonly (Pick<Schemas["ListedBoard"], "id" | "name" | "color" | "icon"> & Partial<Pick<Schemas["ListedBoard"], "is_self" | "model" | "states">>)[]>;
  cardThreads?: Reading<readonly HomeCardRead[] | undefined>;
  upkeep: Reading<Pick<Schemas["UpkeepState"], "attention"> | null | undefined>;
  lines?: Reading<readonly Line[] | undefined>; linesError?: Reading<unknown>; resumeBoard?: (id: string) => Promise<unknown>;
  capacity: Reading<Schemas["Capacity"] | undefined>; capacityError: Reading<unknown>;
  host: Reading<Schemas["HostView"] | undefined>; hostError: Reading<unknown>;
  quota: Reading<Quota | null | undefined>;
  answered?: Reading<Schemas["AnsweredCard"][] | undefined>; refresh?: () => Promise<unknown>;
  conversations: Reading<readonly Conversation[] | undefined>; conversationsError: Reading<unknown>;
  /** The sessions the Director started that nothing above owns, read with the conversations. */
  direct?: Reading<readonly Direct[] | undefined>;
  refreshThreads?: () => Promise<unknown>;
  openDemand?: () => void; fresh?: Reading<{ session: string; card: number } | null>;
  relaunch?: () => void; relaunching?: Reading<boolean>; refusedAt?: Reading<string>;
  /** The setup region of the instance (ADR 0117): a component the layout hands over, so that the shell names no brick; it takes `mode` and draws nothing when the setup is not open. */
  setup?: Component;
  /** The session layer's conversation region, handed over the same way: the Home reads a conversation in it. */
  conversation?: Component;
}

/** What the verdict awaited on a card frees (card 641), for its row. */
const freeing = (a: Awaiting | undefined) => (a?.unblocks?.length ? { unblocks: a.unblocks } : {});

export interface HomeBoard { id: string; name: string; color: string; icon: string }
export interface HomeGroup { board: HomeBoard; cards: Awaiting[]; late: number }

const at = (a: Awaiting) => Date.parse(a.since) || 0;

export interface HomeBoardLine { board: HomeBoard; line: Line; cards: Awaiting[] }

export function homeBoardLines(lines: readonly Line[], boards: readonly HomeBoard[], cards: readonly Awaiting[]): HomeBoardLine[] {
  const rank = new Map(boards.map((b, i) => [b.id, i]));
  const known = new Map(boards.map((b) => [b.id, b]));
  return lines
    .map((line) => ({
      board: known.get(line.board) ?? { id: line.board, name: line.board_name || line.board, color: "", icon: "" },
      line,
      cards: cards.filter((a) => a.card.board === line.board),
    }))
    .sort((x, y) => (rank.get(x.board.id) ?? boards.length) - (rank.get(y.board.id) ?? boards.length));
}

export function homeGroups(cards: readonly Awaiting[], boards: readonly HomeBoard[]): HomeGroup[] {
  const known = new Map(boards.map((b) => [b.id, b]));
  const by = new Map<string, Awaiting[]>();
  for (const a of cards) by.set(a.card.board, [...(by.get(a.card.board) ?? []), a]);
  return [...by]
    .map(([id, list]) => ({
      board: known.get(id) ?? { id, name: list[0]!.card.board_name || id || "Sans board", color: "", icon: "" },
      cards: list,
      late: list.filter((a) => a.late).length,
    }))
    .sort((x, y) => Math.min(...x.cards.map(at)) - Math.min(...y.cards.map(at)));
}

export const homeGesture = (a: Pick<Awaiting, "word">, { label }: Tongue): string => label(HOME_GESTURE_WORDS[a.word === "asks" || a.word === "failed" ? a.word : "awaits"]);

export type HomeGestureKind = "asks" | "awaits" | "failed" | "resume";
export const HOME_GESTURE_WORDS: Record<HomeGestureKind, MessageKey> = { asks: tk("shell.home.answer"), awaits: tk("shell.home.decide"), failed: tk("shell.home.look"), resume: tk("shell.home.resume") };
export const homeThreadGesture = (th: Pick<HomeThread, "card" | "word">): HomeGestureKind => (!th.card ? "resume" : th.word === "asks" || th.word === "failed" ? th.word : "awaits");

export type HomeLevel = "ok" | "warn" | "bad" | "unknown";
export interface HomePart { id: "capacity" | "host" | "quota" | "queue"; label: string; level: HomeLevel | "none"; said: string; to: string }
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

function queuePart(held: string | null, { t }: Tongue): HomePart {
  const base = { id: "queue", label: t("shell.home.parts.queue"), to: "/observability/queue" } as const;
  if (held === null) return { ...base, level: "unknown", said: t("shell.home.unreadable") };
  return held ? { ...base, level: "warn", said: held } : { ...base, level: "ok", said: t("shell.home.queueFree") };
}

export function homeHealth(i: { capacity: Capacity | null | undefined; host: Host | null | undefined; quota: Quota | null | undefined; held: string | null }, tongue: Tongue): HomeHealth {
  const { t } = tongue;
  const parts = [capacityPart(i.capacity, tongue), hostPart(i.host, tongue), quotaPart(i.quota, tongue), queuePart(i.held, tongue)];
  const judged = parts.filter((p): p is HomePart & { level: HomeLevel } => p.level !== "none");
  const worst = judged.reduce((w, p) => (RANK[p.level] > RANK[w.level] ? p : w), judged[0]!);
  const level = worst.level;
  const why = { part: worst.label.toLowerCase(), said: worst.said };
  const headline = level === "ok" ? t("shell.home.healthOk") : worst.id === "capacity" && level !== "unknown" ? t("shell.home.sessions", { said: worst.said }) : level === "unknown" ? t("shell.home.healthUnknown", why) : level === "bad" ? t("shell.home.healthBad", why) : t("shell.home.healthWarn", why);
  return { level, headline, parts, to: worst.to };
}

export type HomeFilter = "hand" | "agent" | "queued" | "failed";
export type HomeScope = HomeFilter | "" | "closed";
const COUNTERS: readonly { key: HomeFilter; tone: HomeCount["tone"] | ((n: number) => HomeCount["tone"]) }[] = [
  { key: "hand", tone: (n) => (n ? "human" : "") }, { key: "agent", tone: "" }, { key: "queued", tone: "" }, { key: "failed", tone: (n) => (n ? "bad" : "") },
];
/** `n`: null while the reads are not done (no figure, never a zero); `said`: its label; `zero`: a figure of 0, drawn dim (never the calm tick); `title`: what the hand adds up, its threads and its cards. */
export interface HomeCount { key: HomeFilter; n: number | null; tone: "" | "human" | "bad" | "ok"; zero: boolean; said: string; title?: string }
export interface HomeQuota { state: "loading" | "unreadable" | "none" | "ok"; level: "ok" | "warn" | "bad"; pct: number; said: string }
export interface HomeBand { counts: HomeCount[]; calm: boolean; quota: HomeQuota }

const COUNT_WORDS: Record<HomeFilter, MessageKey> = { hand: tk("shell.home.band.hand"), agent: tk("shell.home.band.agent"), queued: tk("shell.home.band.queued"), failed: tk("shell.home.band.failed") };

function bandQuota(q: Quota | null | undefined, { t }: Tongue): HomeQuota {
  const base = { level: "ok", pct: 0 } as const;
  if (q === undefined) return { ...base, state: "loading", said: "–" };
  if (q === null) return { ...base, state: "unreadable", said: t("shell.home.unreadable") };
  const used = (q.reading?.windows ?? []).filter((w) => !w.reset).map((w) => w.used);
  if (q.level === "neutral" || !used.length) return { ...base, state: "none", said: t("shell.home.quotaNone") };
  const pct = Math.round(Math.max(...used) * 100);
  return { state: "ok", level: q.level, pct, said: `${pct} %` };
}

/** `cards`: how many of the `hand` are cards on boards; the rest are threads. */
export function homeBand(i: { loading: boolean; hand: number; cards: number; agent: number; queued: number; failed: number; calm: boolean; quota: Quota | null | undefined }, tongue: Tongue): HomeBand {
  const { t, label } = tongue;
  const counts = COUNTERS.map(({ key, tone }): HomeCount => {
    const n = i[key];
    if (i.loading) return { key, n: null, tone: "", zero: false, said: label(COUNT_WORDS[key]) };
    if (key === "hand" && i.calm) return { key, n, tone: "ok", zero: false, said: t("shell.home.band.calm") };
    const title = key === "hand" && n ? { title: `${t("shell.home.band.threads", { n: n - i.cards })} + ${t("shell.home.band.cards", { n: i.cards })}` } : {};
    return { key, n, tone: typeof tone === "function" ? tone(n) : tone, zero: n === 0, said: label(COUNT_WORDS[key]), ...title };
  });
  return { counts, calm: !i.loading && i.calm, quota: bandQuota(i.quota, tongue) };
}


/* `card` is no type to filter by, so it is not in `THREAD_TYPES`. */
export type ThreadType = "conversation" | "board" | "instance" | "learning" | "request" | "card";
export const THREAD_TYPES: readonly ThreadType[] = ["conversation", "board", "instance", "learning", "request"];
export type ThreadState = Conversation["assignment"]["hand"]["who"];
export interface HomeStep { at: number; of: number; label: string }
export type ThreadOutcome = "success" | "failure" | "done" | "dropped";
export interface HomeThread { key: string; type: ThreadType; state: ThreadState; agent: string; title: string; place: string; since: string; minutes: number; session: string; board?: string; card?: number; step?: HomeStep | null; outcome?: ThreadOutcome | ""; said?: string; late?: boolean; word?: string; why?: string; door?: HomeDoor; waiting?: Schemas["WaitingLine"][]; unblocks?: Awaiting["unblocks"]; served?: number; working?: boolean; trace?: HomeTrace; direct?: boolean }
/** What the Director just did to a row held in its place: closed, or replied to. */
export type HomeTrace = "closed" | "said";
/** What does not move (`useThreadHold`): the order of the keys as they were, and the rows touched, each as the act left it. */
export interface HomeHold { order: readonly string[]; gone: Readonly<Record<string, HomeThread>> }
/** A refused act, written under its row. */
export interface HomeFailed { key: string; act: "close" | "send"; why: string }
export type ThreadAct =
  | { act: "relaunch" | "pull" | "decide" | "cancel" | "opened"; thread: HomeThread }
  | { act: "close"; thread: HomeThread; outcome: "done" | "dropped" }
  | { act: "send" | "draft"; thread: HomeThread; text: string }
  | { act: "answer"; card: number; reply: AskReply };
export const homeOpensInPanel = (th: Pick<HomeThread, "card">): boolean => !th.card;
/** A closing the server would take: neither closed, at work nor in line, no delegation still working; a direct session is no assignment, and closes on its own page. */
export const homeCanClose = (th: HomeThread): boolean => !th.card && !th.direct && !th.working && !["closed", "agent", "queued"].includes(th.state);
export const homeCanReply = (th: HomeThread): boolean => (th.door ? th.door.kind !== "instance" || !!th.session : !!th.waiting?.length);
export interface HomeDoor { kind: Conversation["kind"]; agent: string; board: string; name: string; about: string }

const TYPE_OF: Record<Conversation["kind"], ThreadType> = { talk: "conversation", recruit: "conversation", steward: "board", instance: "instance", about: "instance" };
const DAY = 24 * 60;
/** A closed thread is shown that many days; an open one, however old, is still the Director's to see. */
export const CLOSED_THREAD_DAYS = 7;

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
      ...(c.kind === "steward" || c.kind === "recruit" ? { board: c.board } : {}),
      outcome: a.hand.who === "closed" && (a.outcome === "done" || a.outcome === "dropped") ? a.outcome : "", said: a.hand.said, door: { kind: c.kind, agent: a.role, board: c.board, name: a.name, about: c.about },
      ...(a.working ? { working: true } : {}),
    });
  }
  return threads;
}

const DIRECT_STATE: Record<Direct["status"], ThreadState> = {
  held: "queued", starting: "agent", running: "agent", done: "closed", stopped: "closed", failed: "failed", lost: "failed",
};

/** The Director's direct sessions as threads: one is spoken to by its own door and closed on its own page. A finished one is closed, never at the Director's hand: it asked nothing of them by ending. */
export function homeDirectThreads(sessions: readonly Direct[], now: number): HomeThread[] {
  return sessions.map((s) => {
    const state: ThreadState = s.archived ? "closed" : s.pending && s.status !== "held" ? "agent" : DIRECT_STATE[s.status];
    const since = (state === "closed" && s.archived_at) || (state === "closed" || state === "failed" ? s.ended_at : "") || s.started_at;
    return {
      key: `session:${s.id}`, type: "conversation", direct: true, state, agent: "", title: s.title || s.label || s.name, place: "", since,
      minutes: Math.max(0, Math.floor((now - (Date.parse(since) || now)) / 60_000)), session: s.id, door: { kind: "instance", agent: "", board: "", name: s.name, about: "" },
    };
  });
}

/** Where a thread is held, unless its title already says it: a board is named once per row. */
export const homePlaceSaid = (th: Pick<HomeThread, "place" | "title">): string => (th.title.toLowerCase().includes(th.place.toLowerCase()) ? "" : th.place);

export interface HomeCardBoard { id: string; name: string; is_self: boolean; states: readonly { id: string; label: string; end: "" | "success" | "failure" }[] }
/** A board's cards and what each is doing, as the Home draws them. */
interface HomeCards {
  cards: readonly Pick<Schemas["CardView"], "id" | "title" | "state" | "state_at" | "created_at" | "learns" | "learns_name">[];
  activity: Readonly<Record<string, Pick<Schemas["CardActivity"], "word" | "since" | "handler_name">>>;
}
export interface HomeCardRead { board: string; listing?: HomeCards | null; failed: boolean }

const WORD_STATE: Record<string, ThreadState> = {
  asks: "director", awaits: "director", running: "agent", handed: "agent", queued: "queued", failed: "failed", done: "closed",
  paused: "idle", unstarted: "idle", idle: "idle", blocked: "idle", manual: "idle",
};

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
        ...freeing(asked.get(c.id)), ...turnOf(asked.get(c.id), awaiting),
      });
    }
  }
  return threads;
}

const STATE_RANK: Record<ThreadState, number> = { director: 0, failed: 1, agent: 2, queued: 3, idle: 4, closed: 5 };
const SCOPE_STATE: Record<HomeFilter, ThreadState> = { hand: "director", agent: "agent", queued: "queued", failed: "failed" };

/** The place a verdict that frees a card takes in the order the brick served. */
const turnOf = (a: Awaiting | undefined, served: readonly Awaiting[]) => (a?.unblocks?.some((u) => !u.still.length) ? { served: served.indexOf(a) } : {});
// A verdict that frees a card comes before the rest of the Director's hand, in the order the brick served them.
const served = (t: HomeThread) => t.served ?? Number.MAX_SAFE_INTEGER;

export function homeThreadCounts(threads: readonly HomeThread[], cards: number): Record<HomeFilter, number> {
  const n = (s: ThreadState) => threads.filter((t) => t.state === s).length;
  return { hand: n("director") + cards, agent: n("agent"), queued: n("queued"), failed: n("failed") };
}

export const homeIsFresh = (th: Pick<HomeThread, "session" | "card">, fresh: { session: string; card: number } | null): boolean =>
  !!fresh && ((!!fresh.session && th.session === fresh.session) || (!!fresh.card && th.card === fresh.card));

export const homeHandOff = (cards: number, conversations: readonly Conversation[] | undefined, now: number): number => homeThreadCounts(homeThreads(conversations ?? [], now), cards).hand;

export interface HomeThreadView { rows: HomeThread[]; counts: Record<HomeFilter, number>; hiddenClosed: number; typesOff: boolean }

const byTurn = (a: HomeThread, b: HomeThread): number => STATE_RANK[a.state] - STATE_RANK[b.state] || served(a) - served(b) || (a.state === "closed" ? a.minutes - b.minutes : b.minutes - a.minutes);

export function homeThreadView(threads: readonly HomeThread[], scope: HomeScope, types: readonly ThreadType[]): HomeThreadView {
  const kept = threads.filter((t) => types.includes(t.type) && (t.state !== "closed" || t.minutes < CLOSED_THREAD_DAYS * DAY));
  const shown = kept.filter((t) => (scope === "" ? t.state !== "closed" || t.minutes < DAY : scope === "closed" ? t.state === "closed" : t.state === SCOPE_STATE[scope]));
  const rows = [...shown].sort(byTurn);
  const hiddenClosed = scope === "" ? kept.filter((t) => t.state === "closed" && t.minutes >= DAY).length : 0;
  return { rows, counts: homeThreadCounts(threads, 0), hiddenClosed, typesOff: types.length === 0 };
}

/** A group's turn: its cards keep the order the brick served, each thread taking its place among them by `byTurn`. */
function asServed(cards: HomeThread[], threads: HomeThread[]): HomeThread[] {
  const out: HomeThread[] = [];
  let next = 0;
  for (const th of threads.sort(byTurn)) {
    while (next < cards.length && byTurn(cards[next]!, th) <= 0) out.push(cards[next++]!);
    out.push(th);
  }
  return [...out, ...cards.slice(next)];
}

/** A group of the Home's list: a board's rows, or those off the boards (`board` null). `count`: its rows still under the filter (one held on its way out is not counted), `hand`: those at the Director's hand, `oldest` the minutes of their longest wait (-1: none). */
export interface HomeThreadGroup { key: string; board: HomeBoard | null; rows: HomeThread[]; count: number; hand: number; late: number; oldest: number }

/** The list by board: the threads shown and, under « Tout » and « À vous », the cards that await. What `hold` holds keeps its place, drawn as the act left it. No group is empty. */
export function homeThreadGroups(threads: readonly HomeThread[], scope: HomeScope, cards: readonly Awaiting[], boards: readonly HomeBoard[], now: number, hold?: HomeHold | null): HomeThreadGroup[] {
  const waiting: HomeThread[] = (scope === "" || scope === "hand" ? cards : []).map((a) => ({
    key: `card:${a.card.id}`, type: "card", state: "director", agent: "", title: a.card.title, place: "", since: a.since, minutes: Math.max(0, Math.floor((now - at(a)) / 60_000)),
    session: "", board: a.card.board, card: a.card.id, late: a.late, word: a.word, why: a.why, ...(a.waiting?.length ? { waiting: a.waiting } : {}), ...freeing(a),
  }));
  const place = (th: HomeThread) => { const i = hold?.order.indexOf(th.key) ?? -1; return i < 0 ? Infinity : i; };
  const listed: HomeThread[] = [...threads, ...waiting];
  const out = new Set<string>();   // held though no longer under the filter
  for (const touched of Object.values(hold?.gone ?? {})) {
    const i = listed.findIndex((th) => th.key === touched.key);
    if (i < 0) { out.add(touched.key); listed.push(touched); } else if (touched.trace === "closed") listed[i] = touched;
  }
  const by = new Map<string, HomeThread[]>();
  for (const th of listed) {
    const id = th.board ?? "";
    by.set(id, [...(by.get(id) ?? []), th]);
  }
  const rank = (g: HomeThreadGroup) => { const i = boards.findIndex((b) => b.id === g.board?.id); return !g.board ? boards.length + 1 : i < 0 ? boards.length : i; };
  const first = (g: HomeThreadGroup) => Math.min(...g.rows.map(place));
  const fromCards = new Set(waiting.map((th) => th.key));
  const turns = (rows: HomeThread[]) => asServed(rows.filter((th) => fromCards.has(th.key)), rows.filter((th) => !fromCards.has(th.key))).sort((a, b) => (place(a) === place(b) ? 0 : place(a) - place(b)));
  return [...by]
    .map(([id, all]): HomeThreadGroup => {
      const rows = turns(all);
      const counted = rows.filter((th) => !out.has(th.key));
      const mine = counted.filter((th) => th.state === "director");
      const name = cards.find((a) => a.card.board === id)?.card.board_name || rows.find((th) => th.place)?.place || id;
      return {
        key: id ? `board:${id}` : "off",
        board: id ? (boards.find((b) => b.id === id) ?? { id, name, color: "", icon: "" }) : null,
        rows, count: counted.length, hand: mine.length, late: counted.filter((th) => th.late).length, oldest: mine.length ? Math.max(...mine.map((th) => th.minutes)) : -1,
      };
    })
    .sort((x, y) => (first(x) === first(y) ? 0 : first(x) - first(y)) || y.oldest - x.oldest || rank(x) - rank(y));
}

/** The cards that await a verdict or an answer among threads of the hand, to be named before them; none when the hand is cards alone: its groups say them already. */
export function homeVerdicts(groups: readonly HomeThreadGroup[]): HomeThread[] {
  const rows = groups.flatMap((g) => g.rows).filter((th) => th.state === "director");
  return rows.some((th) => !th.card) ? rows.filter((th) => th.card && th.word !== "failed") : [];
}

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

export type HomeSource = "conversations" | "learnings" | "requests" | "cards";
export const THREAD_NOTICE_WORDS: Record<HomeSource, MessageKey> = {
  conversations: tk("shell.home.threads.notice.conversations"), learnings: tk("shell.home.threads.notice.learnings"), requests: tk("shell.home.threads.notice.requests"), cards: tk("shell.home.threads.notice.cards"),
};
export const THREAD_OUTCOME_WORDS: Record<ThreadOutcome, MessageKey> = {
  success: tk("shell.home.threads.outcome.success"), failure: tk("shell.home.threads.outcome.failure"), done: tk("shell.home.threads.outcome.done"), dropped: tk("shell.home.threads.outcome.dropped"),
};

/** The boards the instance made, the posts' aside: a new instance has none, though the core gave its Instance Steward a board of requests (ADR 0051). */
export const homeMadeBoards = <B extends { model?: string }>(boards: readonly B[]): B[] => boards.filter((b) => b.model !== "poste");

export function homeThreadBoards(boards: readonly { id: string; name: string; is_self?: boolean; model?: string; states?: HomeCardBoard["states"] }[]): HomeCardBoard[] {
  return boards.filter((b) => b.is_self || b.model === "poste").map((b) => ({ id: b.id, name: b.name, is_self: !!b.is_self, states: b.states ?? [] }));
}
