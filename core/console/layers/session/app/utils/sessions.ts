import type { Schemas } from "~/utils/gateway.gen";
import type { PageCommands } from "~/utils/keys";
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import { ownerShown, type OwnerShown, type Owners } from "../../../../app/utils/owner.ts";
import { isDirectorKey } from "../../../../app/utils/role.ts";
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
export type RunnerView = Schemas["RunnerView"];
export type ConnectorView = Schemas["ConnectorView"];
export type AccessView = Schemas["AccessView"];
export type ContextView = Schemas["ContextView"];
/** A session as the console reads it again and again (`GET /sessions/{key}`): light, the ledger only. */
export type Detail = Schemas["Detail"];
export type Trace = Schemas["Trace"];
export type TracedRun = Schemas["TracedRun"];
export type TraceStep = Schemas["TraceStep"];
export type Verbatim = Schemas["Verbatim"];
export type VerbatimStep = Schemas["VerbatimStep"];
export type Capacity = Schemas["Capacity"];
export type Ceilings = Schemas["Ceilings"];
export type SetCeilings = Schemas["SetCeilings"];
export type Period = Ceilings["period"];
/** The sliding windows of a budget as a person reads them: display only, the domain holds the rule (`session.model.PERIODS`, the ids `Period`). */
export const PERIODS: readonly { id: Period; label: MessageKey }[] = [{ id: "day", label: tk("session.period.day") }, { id: "week", label: tk("session.period.week") }, { id: "month", label: tk("session.period.month") }];
export const periodLabel = (period: Period, { label }: Tongue) => { const key = PERIODS.find((p) => p.id === period)?.label; return key ? label(key) : period; };
export const CAP_SOURCES = { ledger: tk("session.source.ledger"), env: tk("session.source.env"), default: tk("session.source.default") } as const;

export type Summary = Schemas["Summary"];
export type Listing = Schemas["Listing"];
export type Told = Schemas["Told"];
export interface NewSession { name: string; text: string; cwd: string; model: string; effort: Schemas["Effort"]; role: string; thread: string; files: File[] }
export type NewSessionRequest = Schemas["Tell"];

const STATUS_LABELS: Record<SessionStatus, MessageKey> = {
  running: tk("session.status.running"), starting: tk("session.status.starting"), held: tk("session.status.held"), failed: tk("session.status.failed"),
  lost: tk("session.status.lost"), stopped: tk("session.status.stopped"), done: tk("session.status.done"),
};
/** A session's or a run's status in the reader's language: the ledger's word is never shown. */
export const sessionStatusLabel = (status: SessionStatus, { label }: Pick<Tongue, "label">): string => (STATUS_LABELS[status] ? label(STATUS_LABELS[status]) : status);

export const ONGOING: readonly SessionStatus[] = ["held", "starting", "running"];
export const ENDED: readonly SessionStatus[] = ["done", "failed", "stopped", "lost"];
export const STATUSES: readonly SessionStatus[] = ["running", "starting", "held", "failed", "lost", "stopped", "done"];
export type StatusFilter = "all" | "ongoing" | "ended" | SessionStatus;
export const STATUS_FILTERS: readonly StatusFilter[] = ["all", "ongoing", "ended", ...STATUSES];
export type SortKey = "started" | "cost" | "status" | "name";
export const SORT_KEYS: readonly SortKey[] = ["started", "cost", "status", "name"];

/** A session's page, under the tab Sessions of Observabilité. Its link follows its id, never its name, which archiving frees for
 * another session (docs/GLOSSARY.md, « Party »): the one place the console builds it (ESLint's `debussy/session-link` holds it). */
export const sessionPath = (s: Pick<SessionView, "id">): string => `/observability/sessions/${encodeURIComponent(s.id)}`;

export const emptyNewSession = (): NewSession => ({ name: "", text: "", cwd: "", model: "", effort: "", role: "", thread: "", files: [] });

export function statusTone(status: SessionStatus): Tone {
  if (status === "running" || status === "starting") return "active";
  if (status === "done") return "ok";
  if (status === "held") return "warn";
  if (status === "failed" || status === "lost") return "bad";
  return "neutral";
}

export const isOngoing = (status: SessionStatus) => ONGOING.includes(status);
export const isRunning = (status: SessionStatus) => status === "starting" || status === "running";

export const SIZES = [10, 25, 50] as const;
export const DEFAULT_SIZE = 25;

export interface TableState { q: string; status: StatusFilter; archived: boolean; sort: SortKey; asc: boolean; page: number; size: number }
type RouteQuery = Record<string, string | (string | null)[] | null | undefined>;

const first = (v: RouteQuery[string]) => (Array.isArray(v) ? (v[0] ?? "") : (v ?? ""));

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

export type SessionTab = "chat" | "tree";

export const sessionTab = (query: RouteQuery): SessionTab => (first(query.view) === "tree" ? "tree" : "chat");

/** What goes into the URL: nothing for the conversation, so that a session has a plain address. */
export const sessionTabQuery = (tab: SessionTab): Record<string, string> => (tab === "tree" ? { view: "tree" } : {});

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

export const sessionActs = (show: (t: SessionTab) => void, step?: (by: number) => void) => ({
  "session.chat": () => show("chat"), "session.tree": () => show("tree"),
  "session.link.next": step && (() => step(1)), "session.link.previous": step && (() => step(-1)),
});

export const SESSIONS_COMMANDS: PageCommands = { page: tk("session.title"), list: [
  { id: "sessions.page.next", label: tk("session.commands.pageNext"), icon: "i-lucide-chevron-right", keys: ["n"] },
  { id: "sessions.page.previous", label: tk("session.commands.pagePrevious"), icon: "i-lucide-chevron-left", keys: ["p"] },
  { id: "session.ceilings", label: tk("session.commands.ceilings"), icon: "i-lucide-gauge" },   // no key of its own: the instance may choose one (ADR 0031)
] };

export const sessionPageActs = (page: number, pages: number, show: (page: number) => void) => ({
  "sessions.page.next": page < pages ? () => show(page + 1) : undefined,
  "sessions.page.previous": page > 1 ? () => show(page - 1) : undefined,
});

type ListQuery = Record<string, string | number | boolean>;

function narrowing(s: TableState): ListQuery {
  const out: ListQuery = {};
  if (s.archived) out.all = true;
  if (s.sort !== "started") out.sort = s.sort;
  if (s.asc) out.asc = true;
  return out;
}

export const isTree = (s: TableState) => !s.q.trim() && s.status === "all";

export function toListQuery(s: TableState): ListQuery {
  const out: ListQuery = {};
  if (s.q) out.q = s.q;
  if (s.status !== "all") out.status = s.status;
  const { all, ...order } = narrowing(s);
  if (all) out.all = true;
  if (isTree(s)) out.roots = true;
  return { ...out, ...order, limit: s.size, offset: (s.page - 1) * s.size };
}

export const subSessionsQuery = (id: string, s: TableState): ListQuery => ({ owner: `session:${id}`, ...narrowing(s), limit: 200 });

export const nextSort = (s: TableState, key: SortKey): { sort: SortKey; asc: boolean } =>
  s.sort === key ? { sort: key, asc: !s.asc } : { sort: key, asc: key === "name" };

export const isFiltered = (s: TableState) => !!s.q.trim() || s.status !== "all" || s.archived;

export interface SessionRow { session: SessionView; depth: number; open: boolean; ownerSession: string }

const isSessionKey = (key: string) => !key.includes(":") && key !== "director" && key !== "external";
export const ownerSession = (s: Pick<SessionView, "owner" | "owner_name">) => (isSessionKey(s.owner) ? s.owner_name : "");

export function treeRows(roots: readonly SessionView[], subs: Readonly<Record<string, readonly SessionView[]>>, open: ReadonlySet<string>, depth = 0): SessionRow[] {
  return roots.flatMap((session) => {
    const isOpen = session.sub_sessions > 0 && open.has(session.id);
    const below = isOpen ? treeRows(subs[session.id] ?? [], subs, open, depth + 1) : [];
    return [{ session, depth, open: isOpen, ownerSession: "" }, ...below];
  });
}

export const flatRows = (sessions: readonly SessionView[]): SessionRow[] => sessions.map((session) => ({ session, depth: 0, open: false, ownerSession: ownerSession(session) }));

/** What a session works for in the end, whatever the delegations between; undefined when only an id would say it. */
export function sessionFor(s: SessionView, owners: Owners, tongue: Tongue): OwnerShown | undefined {
  const key = s.place || s.owner;
  if (key.startsWith("assignment:") || isSessionKey(key)) return undefined;
  return ownerShown(owners, key, s.place ? s.place_name : s.owner_name, tongue);
}

/** Who holds a session, in a sentence: « Mission de Bach sur #41 Panier », a link to what the mission works for; the session above, for a
 * sub-session; else its owner as every page names it. Never a mission's key. */
export function sessionOwner(s: SessionView, owners: Owners, tongue: Tongue): { label: string; to?: string } {
  const works = sessionFor(s, owners, tongue);
  if (!s.agent_name) return works ?? { label: ownerSession(s) || "—" };
  const { t } = tongue;
  if (!works || isDirectorKey(s.place)) return { label: t("shell.owner.mission", { name: s.agent_name }) };
  return { label: t("shell.owner.missionOn", { name: s.agent_name, place: works.label }), ...(works.to ? { to: works.to } : {}) };
}

export const sessionFileUrl = (session: string, name: string) => `/api/sessions/${encodeURIComponent(session)}/files/${encodeURIComponent(name)}`;
