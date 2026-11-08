// Ce que la console sait des sessions, sans Vue ni Nuxt : les formes de la passerelle (core/src/debussy/service/session_ops.py)
// et les règles d'affichage (filtre, fil de l'échange). Testé par `pnpm test`.
export interface SessionView {
  id: string; name: string; status: string; started_at: string; ended_at: string | null; cwd: string; model: string;
  cost_usd: number; owner: string; thread: string; runs: number; pending: number; closed: boolean; closed_reason: string; effort: string;
}
export interface RunView { id: string; n: number; status: string; started_at: string; ended_at: string | null; cost_usd: number | null; turns: number | null; result: string; requested_by: string }
export interface MessageView { id: number | null; at: string; sender: string; body: string; state: string; run: string }
export interface StepView { kind: string; text: string }
export interface Detail { session: SessionView; runs: RunView[]; messages: MessageView[]; steps: StepView[] }
export interface Capacity { running: number; cap: number; waiting: number; paused: boolean }
export interface Listing { sessions: SessionView[]; capacity: Capacity }
export interface Told { outcome: string; session: string; name: string; run: string; n: number; why: string }

export const LIVE = ["held", "starting", "running"];
export const ENDED = ["done", "failed", "stopped", "lost"];
export type StatusFilter = "all" | "live" | "ended";

/** Le message lisible d'une erreur de la passerelle (`detail`, une chaîne ou la liste de validation de FastAPI). */
export function errorText(e: unknown): string {
  const err = e as { data?: { detail?: unknown }; message?: string } | null;
  const d = err?.data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x: { msg?: string }) => x?.msg ?? "").filter(Boolean).join(", ") || "requête invalide";
  return err?.message ?? "erreur";
}

/** Les 8 premiers caractères de l'identifiant : de quoi reconnaître une session, et l'adresser (4 suffisent à la CLI). */
export const shortId = (id: string) => id.slice(0, 8);

/** « 2026-11-08T15:00:04Z » → « 08/11 15:00 » (UTC, comme le registre). */
export function shortTime(iso: string | null | undefined): string {
  const m = /^\d{4}-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(iso ?? "");
  return m ? `${m[2]}/${m[1]} ${m[3]}:${m[4]}` : "—";
}

export type Tone = "active" | "ok" | "warn" | "bad" | "neutral";
/** La teinte d'un statut de session : ce qui tourne, ce qui a abouti, ce qui attend, ce qui a échoué. */
export function statusTone(status: string): Tone {
  if (status === "running" || status === "starting") return "active";
  if (status === "done") return "ok";
  if (status === "held") return "warn";
  if (status === "failed" || status === "lost") return "bad";
  return "neutral";
}

export const usd = (n: number) => `$${n.toFixed(2)}`;

export const isLive = (status: string) => LIVE.includes(status);
/** Un run tourne (donc « Arrêter » a quelque chose à tuer) : une session en attente n'a pas encore de run. */
export const isRunning = (status: string) => status === "starting" || status === "running";

/** Les sessions à montrer : les fermées seulement sur demande, un groupe de statuts, une recherche dans le nom, l'ID, l'owner, le fil, le dossier. */
export function filterSessions(all: SessionView[], o: { query?: string; status?: StatusFilter; showClosed?: boolean }): SessionView[] {
  const q = (o.query ?? "").trim().toLowerCase();
  return all.filter((s) => {
    if (s.closed && !o.showClosed) return false;
    if (o.status === "live" && !isLive(s.status)) return false;
    if (o.status === "ended" && !ENDED.includes(s.status)) return false;
    return !q || [s.name, s.id, s.owner, s.thread, s.cwd].some((v) => v.toLowerCase().includes(q));
  });
}

/** La liste vide dit « aucune session ouverte » tant qu'aucun filtre ne la restreint, « aucune ne correspond » sinon. */
export function isNarrowed(all: SessionView[], o: { query?: string; status?: StatusFilter; showClosed?: boolean }): boolean {
  return !!(o.query ?? "").trim() || (o.status ?? "all") !== "all" || (!!o.showClosed && all.length > 0);
}

export type Entry = { at: string; who: string; body: string; kind: "message" | "result"; state?: string };

/** L'échange d'une session : ses messages et le résultat de chaque run, dans l'ordre du temps (à égalité, le message d'abord). */
export function buildThread(d: Detail): Entry[] {
  const msgs = d.messages.map((m): Entry => ({ at: m.at, who: m.sender, body: m.body, kind: "message", state: m.state }));
  const results = d.runs.filter((r) => r.result).map((r): Entry => ({ at: r.ended_at ?? r.started_at, who: `run ${r.n}`, body: r.result, kind: "result" }));
  return [...msgs, ...results].sort((a, b) => a.at.localeCompare(b.at) || (a.kind === b.kind ? 0 : a.kind === "message" ? -1 : 1));
}
