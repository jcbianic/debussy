// Agrégations de l'historique de consommation : fonctions pures (regrouper par X, période, delta, file machine, échecs).
// Aucune dépendance Nuxt : importable par les tests (node --test).
import type { Activity, FailCause, HistRow, HistSession, Model } from "../data/types.ts";
import { ACTIVITIES, CAUSES, MODELS, type GroupBy } from "./vocab.ts";

// `costed` : sessions dont le coût est connu ; `waitKnown` : sessions dont l'attente est connue ; `stopped` : sessions arrêtées (ni réussies, ni
// échouées : elles ne comptent pas dans `fail`). Sur des données simulées, tout est connu.
export type Agg = { n: number; ok: number; fail: number; stopped: number; cost: number; costed: number; quota: number; failCost: number; waited: number; waitTotal: number; waitKnown: number };
// Un échec : une session qui n'a pas réussi et n'a pas été arrêtée à dessein.
export const isFail = (s: Pick<HistRow, "ok" | "stopped">) => !s.ok && !s.stopped;
export const aggregate = (list: HistRow[]): Agg => {
  const a: Agg = { n: list.length, ok: 0, fail: 0, stopped: 0, cost: 0, costed: 0, quota: 0, failCost: 0, waited: 0, waitTotal: 0, waitKnown: 0 };
  for (const s of list) {
    a.cost += s.cost ?? 0; a.quota += s.quota ?? 0;
    if (s.cost !== undefined) a.costed += 1;
    if (s.ok) a.ok += 1; else if (s.stopped) a.stopped += 1; else { a.fail += 1; a.failCost += s.cost ?? 0; }
    if (s.waitMin !== undefined) a.waitKnown += 1;
    if ((s.waitMin ?? 0) > 0) { a.waited += 1; a.waitTotal += s.waitMin!; }
  }
  return a;
};
export const rate = (num: number, den: number) => (den ? num / den : 0);

// Sessions d'une période de `days` jours, décalée de `offset` jours vers le passé (0 = jusqu'à aujourd'hui).
export const inPeriod = <T extends HistRow>(list: T[], days: number, offset = 0) => list.filter((s) => s.day >= offset && s.day < offset + days);

// La période demandée (7, 30, 90 j) est bornée par l'historique disponible ; la précédente n'existe que si elle tient en entier.
export type Period<T> = { span: number; hasPrev: boolean; cur: T[]; prev: T[] };
export function periods<T extends HistRow>(list: T[], days: number, available: number): Period<T> {
  const span = Math.min(days, available);
  const hasPrev = span * 2 <= available;
  return { span, hasPrev, cur: inPeriod(list, span), prev: hasPrev ? inPeriod(list, span, span) : [] };
}

// Variation relative ; null quand il n'y a rien à comparer.
export const delta = (cur: number, prev: number): number | null => (prev ? (cur - prev) / prev : null);

export const OTHERS = "__others";
export const NO_TASK = "__none";
export const groupKey = (s: Pick<HistRow, "context" | "activity" | "task">, by: GroupBy): string =>
  by === "context" ? s.context : by === "activity" ? s.activity : s.task ?? NO_TASK;

export type Group = Agg & { key: string };
// Groupes triés par coût décroissant. Au-delà de `top`, le reste est regroupé sous « autres » (utile pour les tâches).
export function groupHistory(list: HistRow[], by: GroupBy, opts: { top?: number; metric?: "cost" | "quota" } = {}): Group[] {
  const metric = opts.metric ?? "cost";
  const buckets = new Map<string, HistRow[]>();
  for (const s of list) {
    const k = groupKey(s, by);
    (buckets.get(k) ?? buckets.set(k, []).get(k)!).push(s);
  }
  const groups = [...buckets].map(([key, l]) => ({ key, ...aggregate(l) })).sort((a, b) => b[metric] - a[metric]);
  const top = opts.top;
  if (!top || groups.length <= top) return groups;
  const head = groups.slice(0, top);
  const rest = aggregate(list.filter((s) => !head.some((g) => g.key === groupKey(s, by))));
  return [...head, { key: OTHERS, ...rest }];
}

export type DayCol = { day: number; vals: Record<string, number> };
// Une colonne par jour, du plus ancien au plus récent. `keys` fixe les groupes (les autres tombent dans « autres »).
export function dailySeries(list: HistRow[], days: number, by: GroupBy, metric: "cost" | "quota", keys?: string[]): DayCol[] {
  const cols: DayCol[] = [];
  for (let d = days - 1; d >= 0; d--) cols.push({ day: d, vals: {} });
  for (const s of list) {
    if (s.day >= days) continue;
    const col = cols[days - 1 - s.day]!;
    let k = groupKey(s, by);
    if (keys && !keys.includes(k)) k = OTHERS;
    col.vals[k] = (col.vals[k] ?? 0) + (s[metric] ?? 0);
  }
  return cols;
}

export type QuotaDay = { day: number; used: number; unused: number; over: number; partial: boolean };
// Quota consommé par jour contre la capacité du jour (1/7 de la fenêtre de 7 j). La part non utilisée est perdue :
// l'abonnement ne se reporte pas. Aujourd'hui est en cours : on ne compte rien comme perdu.
export function quotaDaily(list: HistSession[], days: number, capacity = 100): QuotaDay[] {
  return dailySeries(list, days, "context", "quota").map((c) => {
    const raw = Object.values(c.vals).reduce((a, b) => a + b, 0);
    const used = Math.min(raw, capacity);
    return { day: c.day, used, unused: c.day === 0 ? 0 : capacity - used, over: Math.max(0, raw - capacity), partial: c.day === 0 };
  });
}

export type QuotaWindow = { fromDay: number; toDay: number; used: number; capacity: number; unusedPct: number };
// Fenêtres de 7 jours terminées, de la plus récente à la plus ancienne. `firstEndedDay` : jour du premier jour de la fenêtre close la plus récente.
export function quotaWindows(list: HistSession[], firstEndedDay: number, count: number, windowDays = 7, capacity = 100): QuotaWindow[] {
  const out: QuotaWindow[] = [];
  for (let k = 0; k < count; k++) {
    const fromDay = firstEndedDay + k * windowDays, toDay = fromDay + windowDays - 1;
    const days = quotaDaily(list.filter((s) => s.day >= fromDay && s.day <= toDay), toDay + 1, capacity).filter((d) => d.day >= fromDay);
    const used = days.reduce((a, d) => a + d.used, 0), cap = capacity * windowDays;
    out.push({ fromDay, toDay, used, capacity: cap, unusedPct: (cap - used) / cap });
  }
  return out;
}

// ─── File machine ───────────────────────────────────────────────────────────────────────────────────────

const WINDOW_START = 480, WINDOW_END = 1200;
export type QueueSim = { sessions: HistSession[]; atCeilingPct: number; waited: number; waitTotal: number; meanWait: number };
// Rejoue la file des sessions machine avec un plafond donné : chaque jour, une session part dès qu'un slot se libère.
// Renvoie une copie avec l'attente recalculée (le cloud n'attend pas), et le temps passé au plafond sur les heures ouvrées
// (8 h-20 h) des jours complets où la machine a travaillé.
export function simulateQueue(list: HistSession[], ceiling: number): QueueSim {
  const slots = Math.max(1, Math.floor(ceiling));
  const byDay = new Map<number, number[]>();
  list.forEach((s, i) => { if (s.where === "local") (byDay.get(s.day) ?? byDay.set(s.day, []).get(s.day)!).push(i); });
  const out = list.map((s) => ({ ...s }));
  let atCeiling = 0, activeDays = 0;
  for (const [day, idx] of byDay) {
    const free: number[] = new Array(slots).fill(0);
    const events: [number, number][] = [];
    for (const i of [...idx].sort((a, b) => list[a]!.arrivalMin - list[b]!.arrivalMin || a - b)) {
      const s = out[i]!;
      let k = 0;
      for (let j = 1; j < slots; j++) if (free[j]! < free[k]!) k = j;
      const start = Math.max(s.arrivalMin, free[k]!);
      s.waitMin = +(start - s.arrivalMin).toFixed(1);
      free[k] = start + s.durMin;
      events.push([Math.max(start, WINDOW_START), 1], [Math.min(start + s.durMin, WINDOW_END), -1]);
    }
    if (day === 0 || idx.length < 10) continue;
    activeDays += 1;
    // Balayage : minutes où tous les slots sont pris. À égalité de temps, les fins passent avant les départs.
    events.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    let occ = 0, last = WINDOW_START;
    for (const [t, d] of events) {
      if (t > last && occ >= slots) atCeiling += t - last;
      if (t > last) last = t;
      occ += d;
    }
  }
  const sessions = out;
  const waits = sessions.filter((s) => s.waitMin > 0);
  const waitTotal = waits.reduce((a, s) => a + s.waitMin, 0);
  return { sessions, atCeilingPct: activeDays ? atCeiling / (activeDays * (WINDOW_END - WINDOW_START)) : 0, waited: waits.length, waitTotal, meanWait: waits.length ? waitTotal / waits.length : 0 };
}

// ─── Machine contre cloud ───────────────────────────────────────────────────────────────────────────────

export type PlacementRow = { activity: Activity; n: number; cloudShare: number; cloudCostShare: number; waitedShare: number; meanWait: number; waitTotal: number };
export function placementByActivity(list: HistSession[]): PlacementRow[] {
  return ACTIVITIES.map((activity) => {
    const l = list.filter((s) => s.activity === activity);
    const cloud = l.filter((s) => s.where === "cloud"), local = l.filter((s) => s.where === "local");
    const a = aggregate(local), cost = aggregate(l).cost;
    return { activity, n: l.length, cloudShare: rate(cloud.length, l.length), cloudCostShare: rate(aggregate(cloud).cost, cost), waitedShare: rate(a.waited, local.length), meanWait: rate(a.waitTotal, a.waited), waitTotal: a.waitTotal };
  });
}
export const placementTotals = (list: HistSession[]) => {
  const cloud = list.filter((s) => s.where === "cloud");
  return { cloudSessions: rate(cloud.length, list.length), cloudCost: rate(aggregate(cloud).cost, aggregate(list).cost) };
};

// ─── Modèle par activité ────────────────────────────────────────────────────────────────────────────────

export type ModelCell = { n: number; share: number; successRate: number; costPerSuccess: number; avgCost: number };
export function modelMatrix(list: HistSession[]): Record<Activity, Record<Model, ModelCell>> {
  const m = {} as Record<Activity, Record<Model, ModelCell>>;
  for (const activity of ACTIVITIES) {
    const l = list.filter((s) => s.activity === activity);
    m[activity] = {} as Record<Model, ModelCell>;
    for (const model of MODELS) {
      const a = aggregate(l.filter((s) => s.model === model));
      m[activity][model] = { n: a.n, share: rate(a.n, l.length), successRate: rate(a.ok, a.n), costPerSuccess: rate(a.cost, a.ok), avgCost: rate(a.cost, a.n) };
    }
  }
  return m;
}

// ─── Échecs ─────────────────────────────────────────────────────────────────────────────────────────────

export type FailureRow = { activity: Activity; n: number; localRate: number; cloudRate: number; localN: number; cloudN: number };
export function failureByActivity(list: HistRow[]): FailureRow[] {
  return ACTIVITIES.map((activity) => {
    const local = list.filter((s) => s.activity === activity && s.where === "local"), cloud = list.filter((s) => s.activity === activity && s.where === "cloud");
    return { activity, n: local.length + cloud.length, localRate: rate(local.filter(isFail).length, local.length), cloudRate: rate(cloud.filter(isFail).length, cloud.length), localN: local.length, cloudN: cloud.length };
  });
}
// `cause` : la chaîne du cœur ; les causes connues de la console d'abord (leur ordre départage les égalités), puis les autres, telles quelles.
// `cost` ne compte que les coûts connus ; `costed` dit combien de sessions en ont un.
export type CauseRow = { cause: string; n: number; cost: number; costed: number };
export function failureCauses(list: HistRow[]): CauseRow[] {
  const fails = list.filter(isFail), seen = [...new Set(fails.flatMap((s) => (s.cause === undefined ? [] : [s.cause])))];
  const order: string[] = [...CAUSES, ...seen.filter((c) => !(CAUSES as string[]).includes(c))];
  return order.map((cause) => { const l = fails.filter((s) => s.cause === cause); return { cause, n: l.length, cost: l.reduce((a, s) => a + (s.cost ?? 0), 0), costed: l.filter((s) => s.cost !== undefined).length }; }).filter((c) => c.n).sort((a, b) => b.n - a.n);
}
// Taux d'échec par jour et par lieu, lissé sur `smooth` jours glissants (un jour a trop peu de sessions cloud).
export function failureDaily(list: HistRow[], days: number, smooth = 3) {
  const cols: { day: number; local: number; cloud: number }[] = [];
  for (let d = days - 1; d >= 0; d--) {
    const w = list.filter((s) => s.day >= d && s.day < d + smooth);
    const f = (where: "local" | "cloud") => { const l = w.filter((s) => s.where === where && !s.stopped); return rate(l.filter(isFail).length, l.length); };
    cols.push({ day: d, local: f("local"), cloud: f("cloud") });
  }
  return cols;
}
// Le taux d'échec par jour, tous lieux confondus (quand le lieu n'est pas connu), lissé comme `failureDaily` ; les sessions arrêtées ne comptent pas.
export function failureDailyTotal(list: HistRow[], days: number, smooth = 3) {
  const cols: { day: number; all: number }[] = [];
  for (let d = days - 1; d >= 0; d--) {
    const w = list.filter((s) => s.day >= d && s.day < d + smooth && !s.stopped);
    cols.push({ day: d, all: rate(w.filter(isFail).length, w.length) });
  }
  return cols;
}
export const recentFailures = <T extends HistRow>(list: T[], n = 8) =>
  list.filter(isFail).sort((a, b) => a.day - b.day || b.arrivalMin - a.arrivalMin).slice(0, n);

// Quantile (interpolation au rang le plus proche) ; 0 pour une liste vide.
export const quantile = (values: number[], q: number) => {
  if (!values.length) return 0;
  const v = [...values].sort((a, b) => a - b);
  return v[Math.min(v.length - 1, Math.max(0, Math.ceil(q * v.length) - 1))]!;
};
