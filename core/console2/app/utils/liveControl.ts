// Dérivations pures du panneau de contrôle branché sur le cœur. Elles ne disent que ce que le cœur mesure : ni modèle, ni lieu,
// ni cause d'échec classée. Les sessions sont les plus récentes (50 au plus) : les chiffres valent pour cette fenêtre, pas par jour.
import type { CardView, IncidentView, SessionRole, SessionView } from "../../contract/contract.ts";
import { L } from "./labels.ts";

export type WatchItem = { key: string; sev: "haut" | "moyen"; title: string; detail: string; to?: string; retry?: string };
export type WatchInput = {
  incidents: Pick<IncidentView, "key" | "type" | "task" | "threshold">[];
  cards: Pick<CardView, "task" | "title" | "blocked">[];
  sessions: Pick<SessionView, "id" | "task" | "role" | "state" | "startedAt" | "finishedAt" | "error">[];
  agentsSuspended: boolean;
  quota: { label: string; percent: number }[];
  host?: { cpu: number; mem: number } | null;
  nowMs: number;
};
const INCIDENT: Record<string, [string, (i: { threshold: number }) => string]> = {
  "framing-iterations": ["Cadrage en boucle", (i) => `${i.threshold} versions de cadrage ou plus sans go`],
  "slow-delivery": ["Livraison lente", (i) => `dépasse ${Math.round(i.threshold / 60000)} min depuis le go`],
  "repeated-test-failure": ["Tests en échec répétés", (i) => `${i.threshold} échecs de tests ou plus`],
  "test-queue-stalled": ["File de tests bloquée", (i) => `en attente de la file de tests depuis plus de ${Math.round(i.threshold / 60000)} min`],
};
// Le titre de chaque type d'incident, dans l'ordre où l'Accueil les range.
export const INCIDENT_TITLE: Record<string, string> = Object.fromEntries(Object.entries(INCIDENT).map(([type, [title]]) => [type, title]));
const HOUR = 3_600_000;
const cap = (t: string) => t.charAt(0).toUpperCase() + t.slice(1);

// Ce que dit une carte retenue : une carte qui attend une place (`blocked.pool`) n'a rien raté, le cœur la relance seul ; seul un vrai échec est un échec.
export function blockedHead(b: NonNullable<CardView["blocked"]>): { waiting: boolean; label: string; cause: string } {
  if (b.pool) return { waiting: true, label: L.tile.waitingSlot, cause: `pool plein : ${b.pool.running}/${b.pool.max}` };
  return { waiting: false, label: b.kind === "framing" ? L.tile.framingFailed : L.tile.stopped, cause: b.reason };
}

// Ce qui demande un geste maintenant, dans l'ordre de gravité. Seuls les gestes que le cœur porte sont proposés (ouvrir, relancer une carte bloquée).
export function watchItems(w: WatchInput): WatchItem[] {
  const out: WatchItem[] = [];
  if (w.agentsSuspended) out.push({ key: "agents", sev: "haut", title: "Agents suspendus", detail: "Aucune nouvelle session ne démarre." });
  for (const i of w.incidents) {
    const [title, text] = INCIDENT[i.type] ?? [i.type, () => ""];
    out.push({ key: `inc-${i.key}`, sev: "moyen", title, detail: `${i.task} · ${text(i)}`, to: `/board/tasks/${i.task}` });
  }
  for (const c of w.cards) {
    if (!c.blocked) continue;
    const h = blockedHead(c.blocked), title = h.waiting ? cap(h.label) : c.blocked.kind === "framing" ? "Cadrage en échec" : "Livraison arrêtée";
    out.push({ key: `blk-${c.task}`, sev: h.waiting ? "moyen" : "haut", title, detail: `${c.title ?? c.task} : ${h.cause}`, to: `/board/tasks/${c.task}`, retry: c.task });
  }
  for (const q of w.quota) if (q.percent >= 80) out.push({ key: `quota-${q.label}`, sev: q.percent >= 95 ? "haut" : "moyen", title: `Quota ${q.label}`, detail: `${Math.round(q.percent)} % consommés.` });
  if (w.host) {
    if (w.host.cpu >= 90) out.push({ key: "cpu", sev: "moyen", title: "Machine saturée", detail: `CPU à ${Math.round(w.host.cpu)} %.` });
    if (w.host.mem >= 90) out.push({ key: "mem", sev: "moyen", title: "Mémoire saturée", detail: `Mémoire à ${Math.round(w.host.mem)} %.` });
  }
  for (const s of w.sessions) {
    const t = Date.parse(s.finishedAt ?? s.startedAt);
    if (s.state === "failed" && w.nowMs - t <= HOUR) out.push({ key: `fail-${s.id}`, sev: "moyen", title: "Session en échec", detail: `${s.task} (${s.role})${s.error ? ` : ${s.error}` : ""}`, to: `/sessions/${encodeURIComponent(s.id)}` });
  }
  return out.sort((a, b) => (a.sev === b.sev ? 0 : a.sev === "haut" ? -1 : 1));
}

export type ContextRoleCost = { context: string; role: SessionRole; cost: number; n: number };
// Coût par contexte et par rôle : le contexte vient de la carte de la tâche ; « inconnu » quand la carte n'est plus dans le snapshot.
export function costByContextRole(sessions: Pick<SessionView, "task" | "role" | "usage">[], cards: Pick<CardView, "task" | "context">[]): ContextRoleCost[] {
  const ctx = new Map(cards.map((c) => [c.task, c.context]));
  const rows = new Map<string, ContextRoleCost>();
  for (const s of sessions) {
    const context = ctx.get(s.task) ?? "inconnu", k = `${context}\u0000${s.role}`;
    const r = rows.get(k) ?? rows.set(k, { context, role: s.role, cost: 0, n: 0 }).get(k)!;
    r.cost += s.usage?.costUsd ?? 0; r.n += 1;
  }
  return [...rows.values()].sort((a, b) => b.cost - a.cost);
}

export type ErrorGroup = { message: string; n: number; cost: number };
// Les messages d'erreur tels que le cœur les donne, regroupés à l'identique (aucune classification inventée).
export function errorsByMessage(sessions: Pick<SessionView, "state" | "error" | "usage">[]): ErrorGroup[] {
  const rows = new Map<string, ErrorGroup>();
  for (const s of sessions) {
    if (s.state !== "failed") continue;
    const message = s.error?.trim() || "sans message";
    const r = rows.get(message) ?? rows.set(message, { message, n: 0, cost: 0 }).get(message)!;
    r.n += 1; r.cost += s.usage?.costUsd ?? 0;
  }
  return [...rows.values()].sort((a, b) => b.n - a.n || b.cost - a.cost);
}

// La fenêtre que couvrent les sessions lues : à dire à côté de tout chiffre, elle ne vaut que quelques heures.
export function windowOf(sessions: Pick<SessionView, "startedAt">[]): { from: string; n: number } | null {
  if (!sessions.length) return null;
  const from = sessions.map((s) => s.startedAt).sort()[0]!;
  return { from, n: sessions.length };
}

// Le plafond de sessions à afficher : sur un vrai cœur, ce sont les emplacements que l'hôte annonce (`HostView.sessions.max`),
// jamais le levier simulé de la console ; `null` quand le cœur ne le dit pas (l'écran affiche « — »). Seule la démo lit le levier.
export function slotCeiling(live: boolean, host: { sessions?: { max: number } } | null | undefined, simulated: number): number | null {
  return live ? host?.sessions?.max ?? null : simulated;
}
