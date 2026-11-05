// Les sessions du cœur telles que la console les affiche (lecture seule). Pures : l'horloge est passée en paramètre.
import type { SessionRole, SessionView } from "../../contract/contract.ts";

export const ROLE_LABEL: Record<SessionRole, string> = { cadrage: "Cadrage", build: "Construction", review: "Review", lecture: "Lecture", analyse: "Analyse", autre: "Session" };
// Le run d'un orchestrateur est une session « autre » de profil orchestration : l'étiquette « Session » ne dirait rien.
export const liveRoleLabel = (s: Pick<SessionView, "role" | "profile">): string => (s.profile === "orchestration" ? "Orchestration" : ROLE_LABEL[s.role]);
export const STATE_LABEL: Record<SessionView["state"], string> = { running: "En cours", done: "Terminée", failed: "Échec" };
export const STATE_COLOR: Record<SessionView["state"], "success" | "neutral" | "error"> = { running: "success", done: "neutral", failed: "error" };

const MIN = 60_000;
// Durée d'une session : celle du cœur quand elle est terminée, sinon le temps écoulé depuis son début (jamais négatif).
export function sessionMinutes(s: Pick<SessionView, "startedAt" | "finishedAt" | "durationMs" | "state">, nowMs: number): number | undefined {
  if (s.durationMs !== undefined) return s.durationMs / MIN;
  if (s.state !== "running") return undefined;
  const t = Date.parse(s.startedAt);
  return Number.isNaN(t) ? undefined : Math.max(0, (nowMs - t) / MIN);
}
export const sinceMinutes = (iso: string, nowMs: number): number => Math.max(0, (nowMs - Date.parse(iso)) / MIN);

export type RoleStat = { role: SessionRole; n: number; failed: number; cost: number; failCost: number };
export type SessionStats = {
  n: number; running: number; done: number; failed: number;
  cost: number; failCost: number;
  // Coût moyen d'une session réussie, et part des sessions terminées qui ont échoué ; `undefined` quand rien n'est terminé.
  costPerOk: number | undefined; failRate: number | undefined;
  byRole: RoleStat[];
};
// Ce que le cœur sait dire des sessions récentes (50 au plus) : le coût mesuré, les échecs, la répartition par rôle.
// Il ne dit ni le modèle, ni le lieu, ni la cause d'un échec : ces chiffres-là ne sont pas dérivés ici.
export function sessionStats(list: Pick<SessionView, "role" | "state" | "usage">[]): SessionStats {
  const cost = (s: Pick<SessionView, "usage">) => s.usage?.costUsd ?? 0;
  const roles = new Map<SessionRole, RoleStat>();
  const out: SessionStats = { n: list.length, running: 0, done: 0, failed: 0, cost: 0, failCost: 0, costPerOk: undefined, failRate: undefined, byRole: [] };
  let okCost = 0;
  for (const s of list) {
    const r = roles.get(s.role) ?? roles.set(s.role, { role: s.role, n: 0, failed: 0, cost: 0, failCost: 0 }).get(s.role)!;
    r.n += 1; r.cost += cost(s); out.cost += cost(s);
    if (s.state === "running") out.running += 1;
    else if (s.state === "done") { out.done += 1; okCost += cost(s); }
    else { out.failed += 1; out.failCost += cost(s); r.failed += 1; r.failCost += cost(s); }
  }
  const finished = out.done + out.failed;
  if (finished) out.failRate = out.failed / finished;
  if (out.done) out.costPerOk = okCost / out.done;
  out.byRole = [...roles.values()].sort((a, b) => b.cost - a.cost);
  return out;
}
