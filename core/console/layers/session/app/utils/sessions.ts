// Le modèle de la brique Session côté console, sans Vue ni Nuxt : les formes de la passerelle (elles miroitent
// core/domain/src/debussy/session/views.py) et les règles d'affichage (teinte d'un statut, filtre, fil de l'échange).
// Testé par `pnpm test`. Les utilitaires communs à toutes les briques sont dans app/utils/ (format, gateway, tone).
import type { Tone } from "~/utils/tone";

export type RunStatus = "starting" | "running" | "done" | "failed" | "stopped" | "lost";
export type SessionStatus = "held" | RunStatus;

export interface SessionView {
  id: string; name: string; status: SessionStatus; started_at: string; ended_at: string | null; owner: string; requester: string; role: string;
  thread: string; cwd: string; model: string; effort: string; cost_usd: number; runs: number; pending: number; archived: boolean; archived_reason: string;
}
export interface RunView { id: string; n: number; status: RunStatus; started_at: string; ended_at: string | null; cost_usd: number | null; turns: number | null; result: string; stop_reason: string }
export interface MessageView { id: number | null; at: string; sender: string; body: string; state: "pending" | "delivered"; run: string }
export interface StepView { kind: string; text: string }
export interface Detail { session: SessionView; runs: RunView[]; messages: MessageView[]; steps: StepView[] }
export interface Capacity { running: number; cap: number; waiting: number; paused: boolean }
export interface Listing { sessions: SessionView[]; capacity: Capacity }
export interface Told { outcome: "started" | "resumed" | "queued" | "held"; session: string; name: string; run: string; n: number; why: string }
/** Le formulaire de création d'une session depuis la console. */
export interface NewSession { name: string; text: string; cwd: string; model: string; effort: string; role: string; thread: string }
/** Ce que la passerelle reçoit pour la créer (POST /sessions) : le nom, le premier message, les options de départ. */
export interface NewSessionRequest { name: string; text: string; start: { cwd: string; model: string; effort: string; role: string; thread: string } }

/** Une session qui tourne ou attend de tourner : le filtre « En cours ». */
export const ONGOING: readonly SessionStatus[] = ["held", "starting", "running"];
export const ENDED: readonly SessionStatus[] = ["done", "failed", "stopped", "lost"];
export type StatusFilter = "all" | "ongoing" | "ended";
export interface Filter { query?: string; status?: StatusFilter; showArchived?: boolean }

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

/** Les sessions à montrer : les archivées seulement sur demande, un groupe de statuts, une recherche dans le nom, l'ID, l'owner, le rôle, le fil, le dossier. */
export function filterSessions(all: SessionView[], o: Filter): SessionView[] {
  const q = (o.query ?? "").trim().toLowerCase();
  return all.filter((s) => {
    if (s.archived && !o.showArchived) return false;
    if (o.status === "ongoing" && !isOngoing(s.status)) return false;
    if (o.status === "ended" && !ENDED.includes(s.status)) return false;
    return !q || [s.name, s.id, s.owner, s.role, s.thread, s.cwd].some((v) => v.toLowerCase().includes(q));
  });
}

/** La liste vide dit « aucune session » tant qu'aucun filtre ne la restreint, « aucune ne correspond » sinon. */
export function isNarrowed(all: SessionView[], o: Filter): boolean {
  return !!(o.query ?? "").trim() || (o.status ?? "all") !== "all" || (!!o.showArchived && all.length > 0);
}

export type Entry = { at: string; who: string; body: string; kind: "message" | "result"; state?: string };

/** Ce qu'un run a rendu : son résultat, ou, s'il a été arrêté sans résultat, l'arrêt et sa raison. */
function outcome(r: RunView): string {
  if (r.result || r.status !== "stopped") return r.result;
  return r.stop_reason ? `arrêté : ${r.stop_reason}` : "arrêté";
}

/** L'échange d'une session : ses messages et ce que chaque run a rendu, dans l'ordre du temps (à égalité, le message d'abord). */
export function buildThread(d: Detail): Entry[] {
  const msgs = d.messages.map((m): Entry => ({ at: m.at, who: m.sender, body: m.body, kind: "message", state: m.state }));
  const results = d.runs.filter((r) => outcome(r)).map((r): Entry => ({ at: r.ended_at ?? r.started_at, who: `run ${r.n}`, body: outcome(r), kind: "result" }));
  return [...msgs, ...results].sort((a, b) => a.at.localeCompare(b.at) || (a.kind === b.kind ? 0 : a.kind === "message" ? -1 : 1));
}
