// Le modèle de la brique Session côté console, sans Vue ni Nuxt : les formes de la passerelle (elles miroitent
// core/domain/debussy/session/views.py) et les règles d'affichage (teinte d'un statut, filtre, fil de l'échange).
// Testé par `pnpm test`. Les utilitaires communs à toutes les briques sont dans app/utils/ (format, gateway, tone).
import type { Tone } from "~/utils/tone";

export type RunStatus = "starting" | "running" | "done" | "failed" | "stopped" | "lost";
export type SessionStatus = "held" | RunStatus;

export interface SessionView {
  id: string; name: string; status: SessionStatus; started_at: string; ended_at: string | null; owner: string; requester: string; role: string; title: string;
  thread: string; cwd: string; model: string; effort: string; cost_usd: number; runs: number; pending: number; archived: boolean; archived_reason: string;
}
export interface ToolView { name: string; arg: string; output: string; ok: boolean }
export interface RunView {
  id: string; n: number; status: RunStatus; started_at: string; ended_at: string | null; cost_usd: number | null; turns: number | null; result: string;
  stop_reason: string; says: string[]; tools: ToolView[];
}
export interface MessageView { id: number | null; at: string; sender: string; body: string; state: "pending" | "delivered"; run: string }
export interface WorkspaceView { repo: string; branch: string; cwd: string; linked: boolean }
export interface ChangeView { path: string; kind: "edit" | "write"; added: number; removed: number; run: number; diff: string[] }
export interface SkillView { name: string; count: number; runs: number[] }
export interface ConnectorView { name: string; status: string; calls: number }
export interface AccessView { mode: string; tools: { name: string; uses: number }[] }
export interface ContextView { used: number; window: number }
/** Le détail d'une session tel que la console le lit (`?full=true`) : l'échange, et ce que les runs ont fait. */
export interface Detail {
  session: SessionView; runs: RunView[]; messages: MessageView[];
  workspace: WorkspaceView | null; changes: ChangeView[]; skills: SkillView[]; connectors: ConnectorView[]; access: AccessView | null; context: ContextView | null;
}
export interface Capacity { running: number; cap: number; waiting: number; paused: boolean }
export interface Listing { sessions: SessionView[]; capacity: Capacity; total: number }
export interface Told { outcome: "started" | "resumed" | "queued" | "held"; session: string; name: string; run: string; n: number; why: string }
/** Le formulaire de création d'une session depuis la console. */
export interface NewSession { name: string; text: string; cwd: string; model: string; effort: string; role: string; thread: string }
/** Ce que la passerelle reçoit pour la créer (POST /sessions) : le nom, le premier message, les options de départ. */
export interface NewSessionRequest { name: string; text: string; start: { cwd: string; model: string; effort: string; role: string; thread: string } }

/** Une session qui tourne ou attend de tourner : le filtre « En cours ». */
export const ONGOING: readonly SessionStatus[] = ["held", "starting", "running"];
export const ENDED: readonly SessionStatus[] = ["done", "failed", "stopped", "lost"];
export type StatusFilter = "all" | "ongoing" | "ended";
export const STATUS_FILTERS: readonly StatusFilter[] = ["all", "ongoing", "ended"];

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

/** Ce que la liste montre : une recherche, un groupe de statuts, les archivées ou non, une page de `size` sessions. Il vit dans l'URL. */
export interface TableState { q: string; status: StatusFilter; archived: boolean; page: number; size: number }
type RouteQuery = Record<string, string | (string | null)[] | null | undefined>;

const first = (v: RouteQuery[string]) => (Array.isArray(v) ? (v[0] ?? "") : (v ?? ""));

/** L'état lu dans l'URL, sans rien exiger : une valeur étrange retombe sur le défaut. */
export function parseTableState(query: RouteQuery): TableState {
  const status = first(query.status) as StatusFilter;
  const page = Number.parseInt(first(query.page), 10);
  const size = Number.parseInt(first(query.size), 10);
  return {
    q: first(query.q).trim(),
    status: STATUS_FILTERS.includes(status) ? status : "all",
    archived: ["1", "true"].includes(first(query.archived)),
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
  if (s.page > 1) out.page = String(s.page);
  if (s.size !== DEFAULT_SIZE) out.size = String(s.size);
  return out;
}

/** Ce qu'on demande à la passerelle pour cette page : le décalage vient de la page et de la taille ; pas de statut quand « toutes ». */
export function toListQuery(s: TableState): Record<string, string | number | boolean> {
  const out: Record<string, string | number | boolean> = {};
  if (s.q) out.q = s.q;
  if (s.status !== "all") out.status = s.status;
  if (s.archived) out.all = true;
  return { ...out, limit: s.size, offset: (s.page - 1) * s.size };
}

/** La liste est « filtrée » quand une recherche, un statut ou les archivées la restreignent (la page n'est pas un filtre). */
export const isFiltered = (s: TableState) => !!s.q.trim() || s.status !== "all" || s.archived;
