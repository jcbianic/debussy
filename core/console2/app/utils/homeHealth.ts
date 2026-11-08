// La santé de la boucle d'auto-amélioration pour l'Accueil. Les stats et les incidents du cœur ne couvrent que l'auto-amélioration
// (pas les autres contextes) : le titre de la section le dit. Fonctions pures, sans horloge ni Nuxt.
import type { IncidentView, StatsView } from "../../contract/contract.ts";
import { INCIDENT_TITLE } from "./liveControl.ts";

const MIN = 60_000;
const DAY_PER_WEEK = 7;

// Les défauts du cœur (variables d'environnement, `src/main.ts`) : le snapshot ne les sert pas, l'interface les étiquette « par défaut ».
export const WAIT_THRESHOLDS = { dayMs: 7.2e6, weekMs: 2.88e7 };

const WAIT_LABEL: Record<string, string> = { verdict: "Attente du verdict" };
const COUNTERS: { key: "delivered" | "rejected" | "reverted" | "unpublished"; one: string; many: string }[] = [
  { key: "delivered", one: "livrée", many: "livrées" },
  { key: "rejected", one: "rejetée", many: "rejetées" },
  { key: "reverted", one: "annulée après atterrissage", many: "annulées après atterrissage" },
  { key: "unpublished", one: "non publiée", many: "non publiées" },
];

export type Health = {
  windowDays: number;
  median?: { min: number; targetMin: number; over: boolean };
  counters: { label: string; n: number }[];
  // Moyennes dérivées du cumul d'attente sur la fenêtre, pas des mesures sur 24 h ou 7 j.
  waits: { cause: string; label: string; perDayMin: number; perWeekMin: number; overDay: boolean; overWeek: boolean }[];
};

export function healthOf(stats: StatsView | undefined, t: { dayMs: number; weekMs: number } = WAIT_THRESHOLDS): Health | null {
  if (!stats) return null;
  const median = stats.delivered.medianMs;
  const counts = { delivered: stats.delivered.count, rejected: stats.rejected, reverted: stats.reverted, unpublished: stats.unpublished ?? 0 };
  return {
    windowDays: stats.windowDays,
    ...(median === null ? {} : { median: { min: median / MIN, targetMin: stats.targetDeliveryMs / MIN, over: median > stats.targetDeliveryMs } }),
    counters: COUNTERS.filter((c) => counts[c.key] > 0).map((c) => ({ label: counts[c.key] > 1 ? c.many : c.one, n: counts[c.key] })),
    waits: stats.windowDays > 0
      ? Object.entries(stats.waitingMs).map(([cause, ms]) => {
        const perDayMs = ms / stats.windowDays, perWeekMs = (ms * DAY_PER_WEEK) / stats.windowDays;
        return { cause, label: WAIT_LABEL[cause] ?? cause, perDayMin: perDayMs / MIN, perWeekMin: perWeekMs / MIN, overDay: perDayMs > t.dayMs, overWeek: perWeekMs > t.weekMs };
      })
      : [],
  };
}

const ENDED = new Set(["delivered", "rejected", "closed"]);
const SHOWN_TASKS = 3;
const ORDER = Object.keys(INCIDENT_TITLE);

export type IncidentGroup = { type: string; title: string; current: { n: number; tasks: string[] }; past: number };

// Les incidents du cœur n'ont ni date ni état clos : on les agrège par type. « En cours » = la carte vit encore ; livrée, rejetée,
// fermée ou absente du snapshot, l'incident est ancien. Une liste d'incidents ne se lirait pas : on compte les tâches.
export function incidentGroups(incidents: Pick<IncidentView, "type" | "task">[], cards: { task: string; step: string }[]): IncidentGroup[] {
  const step = new Map(cards.map((c) => [c.task, c.step]));
  const byType = new Map<string, Set<string>>();
  for (const i of incidents) (byType.get(i.type) ?? byType.set(i.type, new Set()).get(i.type)!).add(i.task);
  const rank = (type: string) => (ORDER.includes(type) ? ORDER.indexOf(type) : ORDER.length);
  return [...byType.entries()]
    .sort(([a], [b]) => rank(a) - rank(b))
    .map(([type, tasks]) => {
      const current = [...tasks].filter((t) => step.has(t) && !ENDED.has(step.get(t)!));
      return { type, title: INCIDENT_TITLE[type] ?? type, current: { n: current.length, tasks: current.slice(0, SHOWN_TASKS) }, past: tasks.size - current.length };
    });
}
