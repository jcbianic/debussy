// Logique pure de l'onglet « Maintenant » : slots, file, plafonds, parts de quota, éléments à traiter.
// Chaque fonction renvoie une copie : la console applique le résultat, l'annulation par toast restaure l'ancien état.
import type { QueueReason, Session } from "../data/types.ts";
import { NO_TASK } from "./consumption.ts";
import type { GroupBy } from "./vocab.ts";

export const isLive = (s: Session) => s.state === "running" || s.state === "waiting-human";
// Une session machine active (même en attente de l'humain) garde son slot ; en pause ou en file, elle le libère.
export const occupiesSlot = (s: Session) => s.where === "local" && isLive(s);
export const slotsUsed = (sessions: Session[]) => sessions.filter(occupiesSlot).length;

export const liveKey = (s: Pick<Session, "context" | "activity" | "task">, by: GroupBy) =>
  by === "context" ? s.context : by === "activity" ? s.activity : s.task || NO_TASK;

export type CeilingPreview = { from: number; to: number; used: number; toQueue: number; toStart: number };
// Effet d'un changement de plafond : des sessions passent en file (les plus récentes d'abord), ou en sortent (les plus anciennes d'abord).
export function ceilingPreview(sessions: Session[], from: number, to: number): CeilingPreview {
  const used = slotsUsed(sessions);
  const running = sessions.filter((s) => s.where === "local" && s.state === "running").length;
  const waiting = sessions.filter((s) => s.where === "local" && s.state === "queued" && s.queueReason === "ceiling").length;
  return { from, to, used, toQueue: Math.min(running, Math.max(0, used - to)), toStart: Math.min(waiting, Math.max(0, to - used)) };
}
export const describeCeiling = (p: CeilingPreview) =>
  p.to === p.from ? "Plafond inchangé."
  : p.toQueue ? `${p.from} → ${p.to} : ${p.toQueue} session${p.toQueue > 1 ? "s" : ""} ${p.toQueue > 1 ? "passeront" : "passera"} en file.`
  : p.toStart ? `${p.from} → ${p.to} : ${p.toStart} session${p.toStart > 1 ? "s" : ""} en file ${p.toStart > 1 ? "démarreront" : "démarrera"}.`
  : `${p.from} → ${p.to} : aucune session touchée.`;

// Remet la machine d'aplomb avec le plafond : surplus en file, file en marche. La pression, le quota et les plafonds de groupe
// ne sont pas touchés (une session en file pour ces raisons-là n'est jamais promue ici).
export function applyCeiling(sessions: Session[], max: number): Session[] {
  const out = sessions.map((s) => ({ ...s }));
  const local = out.filter((s) => s.where === "local");
  let used = local.filter(occupiesSlot).length;
  const running = local.filter((s) => s.state === "running").sort((a, b) => a.startedMin - b.startedMin);
  while (used > max && running.length) {
    const s = running.shift()!;
    s.state = "queued"; s.queueReason = "ceiling";
    used -= 1;
  }
  const queue = local.filter((s) => s.state === "queued" && s.queueReason === "ceiling").sort((a, b) => b.startedMin - a.startedMin);
  while (used < max && queue.length) {
    const s = queue.shift()!;
    s.state = "running"; delete s.queueReason;
    used += 1;
  }
  return out;
}

const patch = (sessions: Session[], id: string, fn: (s: Session) => void) => sessions.map((s) => { if (s.id !== id) return s; const c = { ...s }; fn(c); return c; });
const clearQueue = (s: Session) => { delete s.queueReason; };

export const pauseSession = (sessions: Session[], id: string, max: number) => applyCeiling(patch(sessions, id, (s) => { if (isLive(s)) s.state = "paused"; }), max);
export const stopSession = (sessions: Session[], id: string, max: number) => applyCeiling(patch(sessions, id, (s) => { if (isLive(s) || s.state === "paused" || s.state === "queued") { s.state = "stopped"; clearQueue(s); } }), max);
// Reprise : sur la machine, la session reprend un slot s'il en reste, sinon elle attend.
export const resumeSession = (sessions: Session[], id: string, max: number) =>
  patch(sessions, id, (s) => {
    if (s.state !== "paused") return;
    if (s.where === "local" && slotsUsed(sessions) >= max) { s.state = "queued"; s.queueReason = "ceiling"; } else s.state = "running";
  });
// Déplacement machine ↔ cloud. Vers le cloud, la session part tout de suite (même si elle attendait). Vers la machine,
// elle prend un slot s'il en reste, sinon elle attend le prochain.
export function moveSession(sessions: Session[], id: string, where: "local" | "cloud", max: number): Session[] {
  return patch(sessions, id, (s) => {
    if (s.where === where || s.state === "done" || s.state === "failed" || s.state === "stopped") return;
    s.where = where;
    if (s.state === "queued") { if (where === "cloud") { s.state = "running"; clearQueue(s); } return; }
    if (where === "local" && isLive(s) && slotsUsed(sessions) >= max) { s.state = "queued"; s.queueReason = "ceiling"; }
  });
}

// Mettre en pause tout un groupe : ses sessions actives et celles qui attendent en file se mettent en pause.
export function pauseGroup(sessions: Session[], by: GroupBy, key: string, max: number): Session[] {
  return applyCeiling(sessions.map((s) => (liveKey(s, by) === key && (s.state === "running" || s.state === "queued") ? { ...s, state: "paused" as const, queueReason: undefined } : s)), max);
}
// Plafonner un groupe à N sessions actives : le surplus (les plus récentes) passe en file, raison « plafond du groupe ».
export function capGroup(sessions: Session[], by: GroupBy, key: string, n: number): Session[] {
  const out = sessions.map((s) => ({ ...s }));
  const live = out.filter((s) => liveKey(s, by) === key && isLive(s));
  const surplus = live.filter((s) => s.state === "running").sort((a, b) => a.startedMin - b.startedMin).slice(0, Math.max(0, live.length - n));
  for (const s of surplus) { s.state = "queued"; s.queueReason = "group" satisfies QueueReason; }
  return out;
}
export const groupLiveCount = (sessions: Session[], by: GroupBy, key: string) => sessions.filter((s) => liveKey(s, by) === key && isLive(s)).length;

export type ShareRow = { key: string; percent: number; sessions: number; cost: number; live: number };
// Part de la fenêtre de 5 h consommée par chaque groupe : le pourcentage de la fenêtre réparti au prorata des tokens
// des sessions démarrées dans la fenêtre. La somme des parts vaut toujours le pourcentage de la fenêtre.
export function quotaShare(sessions: Session[], by: GroupBy, windowPercent: number, windowMin = 300): ShareRow[] {
  const inWindow = sessions.filter((s) => s.state !== "queued" && s.startedMin <= windowMin);
  const total = inWindow.reduce((a, s) => a + s.tokens, 0);
  const rows = new Map<string, ShareRow>();
  for (const s of inWindow) {
    const k = liveKey(s, by);
    const r = rows.get(k) ?? rows.set(k, { key: k, percent: 0, sessions: 0, cost: 0, live: 0 }).get(k)!;
    r.percent += total ? (windowPercent * s.tokens) / total : 0;
    r.sessions += 1; r.cost += s.cost; r.live += isLive(s) ? 1 : 0;
  }
  return [...rows.values()].sort((a, b) => b.percent - a.percent);
}

// Projection de fin de fenêtre si le rythme actuel se poursuit (même calcul que la page Quota, sur la fenêtre de 5 h).
export const projectWindow = (percent: number, resetsInMin: number, windowMin = 300) => Math.round((percent / Math.max(windowMin - resetsInMin, 1)) * windowMin);

export type AttentionKind = "incident" | "human" | "stalled" | "budget" | "turns";
export type Attention = {
  key: string; kind: AttentionKind; sev: "haut" | "moyen"; title: string; detail: string;
  // Ce que fait le bouton : ouvrir une page ou agir sur une session.
  action: { label: string; to?: string; run?: "nudge" | "raise-limit" };
  session?: string;
};
type IncidentLike = { key: string; type: string; task: string; threshold: number };
const INCIDENT_TEXT: Record<string, (i: IncidentLike) => [string, string]> = {
  "framing-iterations": (i) => ["Cadrage en boucle", `${i.threshold} versions de cadrage ou plus sans go`],
  "slow-delivery": (i) => ["Livraison lente", `dépasse ${Math.round(i.threshold / 60000)} min depuis le go`],
  "repeated-test-failure": (i) => ["Tests en échec répétés", `${i.threshold} échecs de tests ou plus`],
  "test-queue-stalled": (i) => ["File de tests bloquée", `en attente de la file de tests depuis plus de ${Math.round(i.threshold / 60000)} min`],
};
export function attentionItems(sessions: Session[], incidents: IncidentLike[], opts: { stallMin?: number; ratio?: number } = {}): Attention[] {
  const stallMin = opts.stallMin ?? 10, ratio = opts.ratio ?? 0.85;
  const out: Attention[] = incidents.map((i) => {
    const [title, detail] = INCIDENT_TEXT[i.type]?.(i) ?? [i.type, ""];
    return { key: `inc-${i.key}`, kind: "incident", sev: "moyen", title, detail: `${i.task} · ${detail}`, action: { label: "Ouvrir la carte", to: `/board/tasks/${i.task}` } };
  });
  for (const s of sessions) {
    const label = `${s.agent}${s.task ? ` · ${s.task}` : ""}`;
    if (s.state === "waiting-human") out.push({ key: `human-${s.id}`, kind: "human", sev: "haut", title: "Attend l'humain", detail: `${label} (${s.id}) attend ta réponse.`, session: s.id, action: { label: "Répondre", to: `/sessions/${s.id}` } });
    if (s.state === "running" && (s.idleMin ?? 0) >= stallMin) out.push({ key: `stall-${s.id}`, kind: "stalled", sev: (s.idleMin ?? 0) >= 30 ? "haut" : "moyen", title: "Session bloquée", detail: `${label} (${s.id}) : aucune activité depuis ${Math.round(s.idleMin!)} min.`, session: s.id, action: { label: "Relancer", run: "nudge" } });
    if (isLive(s) && s.cost >= ratio * s.budget) out.push({ key: `budget-${s.id}`, kind: "budget", sev: s.cost >= s.budget ? "haut" : "moyen", title: "Budget presque épuisé", detail: `${label} (${s.id}) : ${s.cost.toFixed(2)} $ sur ${s.budget.toFixed(2)} $.`, session: s.id, action: { label: "Relever de 50 %", run: "raise-limit" } });
    if (isLive(s) && s.turns >= ratio * s.maxTurns) out.push({ key: `turns-${s.id}`, kind: "turns", sev: s.turns >= s.maxTurns ? "haut" : "moyen", title: "Tours presque épuisés", detail: `${label} (${s.id}) : ${s.turns} tours sur ${s.maxTurns}.`, session: s.id, action: { label: "Relever de 50 %", run: "raise-limit" } });
  }
  return out.sort((a, b) => (a.sev === b.sev ? 0 : a.sev === "haut" ? -1 : 1));
}
// Actions des éléments « à traiter » : relancer une session qui ne bouge plus, relever son budget ou ses tours de moitié.
export const nudgeSession = (sessions: Session[], id: string) => sessions.map((s) => (s.id === id ? { ...s, idleMin: 0 } : s));
export const raiseLimit = (sessions: Session[], id: string, kind: "budget" | "turns") =>
  sessions.map((s) => (s.id !== id ? s : kind === "budget" ? { ...s, budget: +(s.budget * 1.5).toFixed(2) } : { ...s, maxTurns: Math.ceil(s.maxTurns * 1.5) }));
