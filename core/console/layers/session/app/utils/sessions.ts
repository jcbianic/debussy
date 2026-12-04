// The Session brick's model in the console, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts: never written by hand) and the display rules (a status's tint, filter, the thread of the exchange).
// Tested by `pnpm test`. The utilities shared by every brick are in app/utils/ (format, gateway, tone).
import type { Schemas } from "~/utils/gateway.gen";
import type { PageCommands } from "~/utils/keys";
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { Tone } from "~/utils/tone";

export type RunStatus = Schemas["RunStatus"];
export type SessionStatus = Schemas["SessionStatus"];
export type SessionView = Schemas["SessionView"];
export type ToolView = Schemas["ToolView"];
export type RunView = Schemas["RunView"];
export type InForceView = Schemas["InForceView"];
export type MessageView = Schemas["MessageView"];
export type AttachmentView = Schemas["AttachmentView"];
export type ChangeView = Schemas["ChangeView"];
export type SkillView = Schemas["SkillView"];
/** A place where runs happen (`GET /runners`): the Hub's own, whose id is `''`, or a Director's machine. */
export type RunnerView = Schemas["RunnerView"];
export type ConnectorView = Schemas["ConnectorView"];
export type AccessView = Schemas["AccessView"];
export type ContextView = Schemas["ContextView"];
/** A session as the console reads it again and again (`GET /sessions/{key}`): light, the ledger only. */
export type Detail = Schemas["Detail"];
/** What its runs did (`GET /sessions/{key}/trace`): dearer, read again while a run goes. */
export type Trace = Schemas["Trace"];
export type TracedRun = Schemas["TracedRun"];
export type TraceStep = Schemas["TraceStep"];
/** The whole text of what a run said and did, read again from its stream on demand (`GET /sessions/{key}/verbatim`). */
export type Verbatim = Schemas["Verbatim"];
export type VerbatimStep = Schemas["VerbatimStep"];
export type Capacity = Schemas["Capacity"];
/** The caps on the runs at once, where the cap comes from and its bounds; and what sets it (`PUT /sessions/ceilings`). */
export type Ceilings = Schemas["Ceilings"];
export type SetCeilings = Schemas["SetCeilings"];
export type Period = Ceilings["period"];
/** The sliding windows of a budget as a person reads them: display only, the domain holds the rule (`session.model.PERIODS`, the ids `Period`). */
export const PERIODS: readonly { id: Period; label: MessageKey }[] = [{ id: "day", label: tk("session.period.day") }, { id: "week", label: tk("session.period.week") }, { id: "month", label: tk("session.period.month") }];
export const periodLabel = (period: Period, { label }: Tongue) => { const key = PERIODS.find((p) => p.id === period)?.label; return key ? label(key) : period; };
/** Where the cap on the runs at once comes from, as a person reads it: a table of keys, said by `label()`. */
export const CAP_SOURCES = { ledger: tk("session.source.ledger"), env: tk("session.source.env"), default: tk("session.source.default") } as const;

/** The state of every session, whatever the page: how many (not archived) in each status, what the runs cost. */
export type Summary = Schemas["Summary"];
export type Listing = Schemas["Listing"];
export type Told = Schemas["Told"];
/** The form to create a session from the console. */
export interface NewSession { name: string; text: string; cwd: string; model: string; effort: Schemas["Effort"]; role: string; thread: string; files: File[] }
/** What the gateway receives to create it (POST /sessions): the name, the first message, the start options. */
export type NewSessionRequest = Schemas["Tell"];

/** The word each status shows (the ledger's own words, in both languages today): a table of keys, said by `label()`. */
export const STATUS_LABELS: Record<SessionStatus, MessageKey> = {
  running: tk("session.status.running"), starting: tk("session.status.starting"), held: tk("session.status.held"), failed: tk("session.status.failed"),
  lost: tk("session.status.lost"), stopped: tk("session.status.stopped"), done: tk("session.status.done"),
};

/** A session that runs or waits to run: the « En cours » filter. */
export const ONGOING: readonly SessionStatus[] = ["held", "starting", "running"];
export const ENDED: readonly SessionStatus[] = ["done", "failed", "stopped", "lost"];
/** The statuses from the most pressing to the calmest: what runs, what waits, what ended badly, what is stopped, what went through. */
export const STATUSES: readonly SessionStatus[] = ["running", "starting", "held", "failed", "lost", "stopped", "done"];
/** All, a group (ongoing, ended), or a single status (what the rail filters). */
export type StatusFilter = "all" | "ongoing" | "ended" | SessionStatus;
export const STATUS_FILTERS: readonly StatusFilter[] = ["all", "ongoing", "ended", ...STATUSES];
/** The list's orders; each goes down by default (the newest, the dearest, the most pressing), except the name. */
export type SortKey = "started" | "cost" | "status" | "name";
export const SORT_KEYS: readonly SortKey[] = ["started", "cost", "status", "name"];

/** A session's page, under the tab Sessions of Observabilité. Its link follows its id, never its name, which archiving frees for
 * another session (docs/GLOSSARY.md, « Party »): the one place the console builds it (ESLint's `debussy/session-link` holds it). */
export const sessionPath = (s: Pick<SessionView, "id">): string => `/observability/sessions/${encodeURIComponent(s.id)}`;

/** An empty creation form. */
export const emptyNewSession = (): NewSession => ({ name: "", text: "", cwd: "", model: "", effort: "", role: "", thread: "", files: [] });

/** The tint of a session's status: what runs, what went through, what waits, what failed. */
export function statusTone(status: SessionStatus): Tone {
  if (status === "running" || status === "starting") return "active";
  if (status === "done") return "ok";
  if (status === "held") return "warn";
  if (status === "failed" || status === "lost") return "bad";
  return "neutral";
}

export const isOngoing = (status: SessionStatus) => ONGOING.includes(status);
/** A run goes (so « Arrêter » has something to interrupt): a waiting session has no run yet. */
export const isRunning = (status: SessionStatus) => status === "starting" || status === "running";

/** The page sizes offered, and the default one. */
export const SIZES = [10, 25, 50] as const;
export const DEFAULT_SIZE = 25;

/** What the list shows: a search, a status, the archived or not, an order, a page of `size` sessions. It lives in the URL. */
export interface TableState { q: string; status: StatusFilter; archived: boolean; sort: SortKey; asc: boolean; page: number; size: number }
type RouteQuery = Record<string, string | (string | null)[] | null | undefined>;

const first = (v: RouteQuery[string]) => (Array.isArray(v) ? (v[0] ?? "") : (v ?? ""));

/** The state read from the URL, demanding nothing: an odd value falls back to the default. */
export function parseTableState(query: RouteQuery): TableState {
  const status = first(query.status) as StatusFilter;
  const sort = first(query.sort) as SortKey;
  const page = Number.parseInt(first(query.page), 10);
  const size = Number.parseInt(first(query.size), 10);
  return {
    q: first(query.q).trim(),
    status: STATUS_FILTERS.includes(status) ? status : "all",
    archived: ["1", "true"].includes(first(query.archived)),
    sort: SORT_KEYS.includes(sort) ? sort : "started",
    asc: ["1", "true"].includes(first(query.asc)),
    page: page >= 1 ? page : 1,
    size: (SIZES as readonly number[]).includes(size) ? size : DEFAULT_SIZE,
  };
}

/** What goes into the URL: only what is not the default, so that a plain list has a plain address. */
export function toRouteQuery(s: TableState): Record<string, string> {
  const out: Record<string, string> = {};
  if (s.q) out.q = s.q;
  if (s.status !== "all") out.status = s.status;
  if (s.archived) out.archived = "1";
  if (s.sort !== "started") out.sort = s.sort;
  if (s.asc) out.asc = "1";
  if (s.page > 1) out.page = String(s.page);
  if (s.size !== DEFAULT_SIZE) out.size = String(s.size);
  return out;
}

/** What a session's page shows under its header: its conversation (the default) or its tree. It lives in the URL (`?view=tree`). */
export type SessionTab = "chat" | "tree";

/** The tab the URL asks for; an odd value is the conversation. */
export const sessionTab = (query: RouteQuery): SessionTab => (first(query.view) === "tree" ? "tree" : "chat");

/** What goes into the URL: nothing for the conversation, so that a session has a plain address. */
export const sessionTabQuery = (tab: SessionTab): Record<string, string> => (tab === "tree" ? { view: "tree" } : {});

/** The tabs of a session's page; the tree's counts its sessions once there are sub-sessions. */
export const sessionTabs = (sessions: number, { t }: Tongue): { id: SessionTab; label: string; hint: string }[] => [
  { id: "chat", label: t("session.tabs.chat"), hint: t("session.tabs.chatHint") },
  { id: "tree", label: sessions > 1 ? t("session.tabs.treeCount", { n: sessions }) : t("session.tabs.tree"), hint: t("session.tabs.treeHint") },
];

/** A session page's commands (ADR 0031): a tab each (c, the conversation; a, the tree) and, in the tree, the next and the previous link
 * (j, k). The page declares them in its meta and gives them their acts (`sessionActs`). */
export const SESSION_COMMANDS: PageCommands = { page: tk("session.one"), list: [
  { id: "session.chat", label: tk("session.commands.chat"), icon: "i-lucide-messages-square", keys: ["c"] },
  { id: "session.tree", label: tk("session.commands.tree"), icon: "i-lucide-network", keys: ["a"] },
  { id: "session.link.next", label: tk("session.commands.linkNext"), icon: "i-lucide-chevron-down", keys: ["j"] },
  { id: "session.link.previous", label: tk("session.commands.linkPrevious"), icon: "i-lucide-chevron-up", keys: ["k"] },
] };

/** Their acts: a tab each, and the links' steps when there is one to take (`step`, given in the tree with two links or more). */
export const sessionActs = (show: (t: SessionTab) => void, step?: (by: number) => void) => ({
  "session.chat": () => show("chat"), "session.tree": () => show("tree"),
  "session.link.next": step && (() => step(1)), "session.link.previous": step && (() => step(-1)),
});

/** The sessions' table's commands: the next page (n) and the previous one (p), and the ceilings, which the rail shows. */
export const SESSIONS_COMMANDS: PageCommands = { page: tk("session.title"), list: [
  { id: "sessions.page.next", label: tk("session.commands.pageNext"), icon: "i-lucide-chevron-right", keys: ["n"] },
  { id: "sessions.page.previous", label: tk("session.commands.pagePrevious"), icon: "i-lucide-chevron-left", keys: ["p"] },
  { id: "session.ceilings", label: tk("session.commands.ceilings"), icon: "i-lucide-gauge" },   // no key of its own: the instance may choose one (ADR 0031)
] };

/** Their acts, when there is such a page (the page gives `session.ceilings` its own: it opens the rail's section). */
export const sessionPageActs = (page: number, pages: number, show: (page: number) => void) => ({
  "sessions.page.next": page < pages ? () => show(page + 1) : undefined,
  "sessions.page.previous": page > 1 ? () => show(page - 1) : undefined,
});

type ListQuery = Record<string, string | number | boolean>;

/** The order and the archived, as the gateway reads them: nothing when it is the default. */
function narrowing(s: TableState): ListQuery {
  const out: ListQuery = {};
  if (s.archived) out.all = true;
  if (s.sort !== "started") out.sort = s.sort;
  if (s.asc) out.asc = true;
  return out;
}

/** A list as trees as long as nothing narrows it: the roots, and under each its sub-sessions. A search or a status shows flat every
 * session that matches, sub-sessions included. */
export const isTree = (s: TableState) => !s.q.trim() && s.status === "all";

/** What is asked of the gateway for this page: the roots alone as a tree; the offset comes from the page and the size. */
export function toListQuery(s: TableState): ListQuery {
  const out: ListQuery = {};
  if (s.q) out.q = s.q;
  if (s.status !== "all") out.status = s.status;
  const { all, ...order } = narrowing(s);
  if (all) out.all = true;
  if (isTree(s)) out.roots = true;
  return { ...out, ...order, limit: s.size, offset: (s.page - 1) * s.size };
}

/** A session's sub-sessions (those it is the owner of), asked for by its id, in the table's order. */
export const subSessionsQuery = (id: string, s: TableState): ListQuery => ({ owner: `session:${id}`, ...narrowing(s), limit: 200 });

/** Clicking a column: the same one reverses its order; another starts in its natural direction (descending, except the name). */
export const nextSort = (s: TableState, key: SortKey): { sort: SortKey; asc: boolean } =>
  s.sort === key ? { sort: key, asc: !s.asc } : { sort: key, asc: key === "name" };

/** The list is « filtered » when a search, a status or the archived narrow it (the page is not a filter). */
export const isFiltered = (s: TableState) => !!s.q.trim() || s.status !== "all" || s.archived;

/** A row of the table: the session, its depth (0 for a root), unfolded or not, and when flat the name of its owner session. */
export interface SessionRow { session: SessionView; depth: number; open: boolean; ownerSession: string }

/** A party's key (views.py, `model.key`) is a session's id, or a word: `director`, `external`, `<kind>:<ref>`. */
const isSessionKey = (key: string) => !key.includes(":") && key !== "director" && key !== "external";
/** The name of the owner session, empty if the owner is not a session. */
export const ownerSession = (s: Pick<SessionView, "owner" | "owner_name">) => (isSessionKey(s.owner) ? s.owner_name : "");

/** The tree to draw: each root, then, if it is unfolded, its sub-sessions read (by their owner's id) one notch further, and so on. */
export function treeRows(roots: readonly SessionView[], subs: Readonly<Record<string, readonly SessionView[]>>, open: ReadonlySet<string>, depth = 0): SessionRow[] {
  return roots.flatMap((session) => {
    const isOpen = session.sub_sessions > 0 && open.has(session.id);
    const below = isOpen ? treeRows(subs[session.id] ?? [], subs, open, depth + 1) : [];
    return [{ session, depth, open: isOpen, ownerSession: "" }, ...below];
  });
}

/** The flat list: a sub-session says which session it is the sub-session of. */
export const flatRows = (sessions: readonly SessionView[]): SessionRow[] => sessions.map((session) => ({ session, depth: 0, open: false, ownerSession: ownerSession(session) }));

/** Where the gateway serves a file attached to a message of a session (inline, for an image or a video to be drawn). */
export const sessionFileUrl = (session: string, name: string) => `/api/sessions/${encodeURIComponent(session)}/files/${encodeURIComponent(name)}`;
