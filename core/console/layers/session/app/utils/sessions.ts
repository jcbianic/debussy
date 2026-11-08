// Le modèle de la brique Session côté console, sans Vue ni Nuxt : les formes de la passerelle (générées depuis son OpenAPI, voir
// app/utils/gateway.gen.ts : jamais écrites à la main) et les règles d'affichage (teinte d'un statut, filtre, fil de l'échange).
// Testé par `pnpm test`. Les utilitaires communs à toutes les briques sont dans app/utils/ (format, gateway, tone).
import type { Schemas } from "~/utils/gateway.gen";
import type { Tone } from "~/utils/tone";

export type RunStatus = Schemas["RunStatus"];
export type SessionStatus = Schemas["SessionStatus"];
export type SessionView = Schemas["SessionView"];
export type ToolView = Schemas["ToolView"];
export type RunView = Schemas["RunView"];
export type MessageView = Schemas["MessageView"];
export type WorkspaceView = Schemas["WorkspaceView"];
export type ChangeView = Schemas["ChangeView"];
export type SkillView = Schemas["SkillView"];
export type ConnectorView = Schemas["ConnectorView"];
export type AccessView = Schemas["AccessView"];
export type ContextView = Schemas["ContextView"];
/** Une session telle que la console la relit en continu (`GET /sessions/{key}`) : légère, le registre seulement. */
export type Detail = Schemas["Detail"];
/** Ce que ses runs ont fait (`GET /sessions/{key}/trace`) : plus cher, relu tant qu'un run tourne. */
export type Trace = Schemas["Trace"];
export type TracedRun = Schemas["TracedRun"];
export type Capacity = Schemas["Capacity"];
/** L'état de toutes les sessions, quelle que soit la page : combien (non archivées) dans chaque statut, ce que les runs ont coûté. */
export type Summary = Schemas["Summary"];
export type Listing = Schemas["Listing"];
export type Told = Schemas["Told"];
/** Le formulaire de création d'une session depuis la console. */
export interface NewSession { name: string; text: string; cwd: string; model: string; effort: Schemas["Effort"]; role: string; thread: string }
/** Ce que la passerelle reçoit pour la créer (POST /sessions) : le nom, le premier message, les options de départ. */
export type NewSessionRequest = Schemas["Tell"];

/** Une session qui tourne ou attend de tourner : le filtre « En cours ». */
export const ONGOING: readonly SessionStatus[] = ["held", "starting", "running"];
export const ENDED: readonly SessionStatus[] = ["done", "failed", "stopped", "lost"];
/** Les statuts du plus pressant au plus calme : ce qui tourne, ce qui attend, ce qui a mal fini, ce qui est arrêté, ce qui a abouti. */
export const STATUSES: readonly SessionStatus[] = ["running", "starting", "held", "failed", "lost", "stopped", "done"];
/** Toutes, un groupe (en cours, terminées), ou un seul statut (ce que le rail filtre). */
export type StatusFilter = "all" | "ongoing" | "ended" | SessionStatus;
export const STATUS_FILTERS: readonly StatusFilter[] = ["all", "ongoing", "ended", ...STATUSES];
/** Les ordres de la liste ; chacun descend par défaut (le plus récent, le plus cher, le plus pressant), sauf le nom. */
export type SortKey = "started" | "cost" | "status" | "name";
export const SORT_KEYS: readonly SortKey[] = ["started", "cost", "status", "name"];

/** Un formulaire de création vide. */
export const emptyNewSession = (): NewSession => ({ name: "", text: "", cwd: "", model: "", effort: "", role: "", thread: "" });

/** La teinte d'un statut de session : ce qui tourne, ce qui a abouti, ce qui attend, ce qui a échoué. */
export function statusTone(status: SessionStatus): Tone {
  if (status === "running" || status === "starting") return "active";
  if (status === "done") return "ok";
  if (status === "held") return "warn";
  if (status === "failed" || status === "lost") return "bad";
  return "neutral";
}

export const isOngoing = (status: SessionStatus) => ONGOING.includes(status);
/** Un run tourne (donc « Arrêter » a quelque chose à interrompre) : une session en attente n'a pas encore de run. */
export const isRunning = (status: SessionStatus) => status === "starting" || status === "running";

/** Les tailles de page proposées, et celle par défaut. */
export const SIZES = [10, 25, 50] as const;
export const DEFAULT_SIZE = 25;

/** Ce que la liste montre : une recherche, un statut, les archivées ou non, un ordre, une page de `size` sessions. Il vit dans l'URL. */
export interface TableState { q: string; status: StatusFilter; archived: boolean; sort: SortKey; asc: boolean; page: number; size: number }
type RouteQuery = Record<string, string | (string | null)[] | null | undefined>;

const first = (v: RouteQuery[string]) => (Array.isArray(v) ? (v[0] ?? "") : (v ?? ""));

/** L'état lu dans l'URL, sans rien exiger : une valeur étrange retombe sur le défaut. */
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

/** Ce qui va dans l'URL : seulement ce qui n'est pas le défaut, pour qu'une liste simple ait une adresse simple. */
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

type ListQuery = Record<string, string | number | boolean>;

/** L'ordre et les archivées, tels que la passerelle les lit : rien quand c'est le défaut. */
function narrowing(s: TableState): ListQuery {
  const out: ListQuery = {};
  if (s.archived) out.all = true;
  if (s.sort !== "started") out.sort = s.sort;
  if (s.asc) out.asc = true;
  return out;
}

/** Une liste en arbres tant que rien ne la restreint : les racines, et sous chacune ses sous-sessions. Une recherche ou un statut montre
 * à plat toutes les sessions qui correspondent, sous-sessions comprises. */
export const isTree = (s: TableState) => !s.q.trim() && s.status === "all";

/** Ce qu'on demande à la passerelle pour cette page : les racines seules en arbre ; le décalage vient de la page et de la taille. */
export function toListQuery(s: TableState): ListQuery {
  const out: ListQuery = {};
  if (s.q) out.q = s.q;
  if (s.status !== "all") out.status = s.status;
  const { all, ...order } = narrowing(s);
  if (all) out.all = true;
  if (isTree(s)) out.roots = true;
  return { ...out, ...order, limit: s.size, offset: (s.page - 1) * s.size };
}

/** Les sous-sessions d'une session (celles dont elle est l'owner), demandées par son id, dans l'ordre de la table. */
export const subSessionsQuery = (id: string, s: TableState): ListQuery => ({ owner: `session:${id}`, ...narrowing(s), limit: 200 });

/** Cliquer une colonne : la même retourne son ordre ; une autre commence dans son sens naturel (descendant, sauf le nom). */
export const nextSort = (s: TableState, key: SortKey): { sort: SortKey; asc: boolean } =>
  s.sort === key ? { sort: key, asc: !s.asc } : { sort: key, asc: key === "name" };

/** La liste est « filtrée » quand une recherche, un statut ou les archivées la restreignent (la page n'est pas un filtre). */
export const isFiltered = (s: TableState) => !!s.q.trim() || s.status !== "all" || s.archived;

/** Une ligne de la table : la session, sa profondeur (0 pour une racine), dépliée ou non, et à plat le nom de sa session owner. */
export interface SessionRow { session: SessionView; depth: number; open: boolean; ownerSession: string }

/** Une clé de partie (views.py, `model.key`) est l'id d'une session, ou un mot : `director`, `external`, `<genre>:<ref>`. */
const isSessionKey = (key: string) => !key.includes(":") && key !== "director" && key !== "external";
/** Le nom de la session owner, vide si l'owner n'est pas une session. */
export const ownerSession = (s: Pick<SessionView, "owner" | "owner_name">) => (isSessionKey(s.owner) ? s.owner_name : "");

/** L'arbre à dessiner : chaque racine, puis, si elle est dépliée, ses sous-sessions lues (par id de leur owner) un cran plus loin, et ainsi de suite. */
export function treeRows(roots: readonly SessionView[], subs: Readonly<Record<string, readonly SessionView[]>>, open: ReadonlySet<string>, depth = 0): SessionRow[] {
  return roots.flatMap((session) => {
    const isOpen = session.sub_sessions > 0 && open.has(session.id);
    const below = isOpen ? treeRows(subs[session.id] ?? [], subs, open, depth + 1) : [];
    return [{ session, depth, open: isOpen, ownerSession: "" }, ...below];
  });
}

/** La liste à plat : une sous-session dit de quelle session elle est la sous-session. */
export const flatRows = (sessions: readonly SessionView[]): SessionRow[] => sessions.map((session) => ({ session, depth: 0, open: false, ownerSession: ownerSession(session) }));
