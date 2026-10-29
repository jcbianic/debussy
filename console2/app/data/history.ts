// Historique de consommation simulé : 60 jours, ≈ 55 sessions par jour ouvré. Déterministe (même graine, mêmes données).
// Il contient un pic d'échecs « limite de débit » sur le cloud il y a 2-3 jours, et une file machine réellement simulée
// (plafond de 6 sessions) : les attentes ne sont pas tirées au hasard, elles viennent de l'occupation des slots.
import type { Activity, Context, FailCause, HistSession, Model } from "./types.ts";
import { simulateQueue } from "../utils/consumption.ts";
import { ACTIVITIES, defaultLevers } from "../utils/vocab.ts";

export const HISTORY_DAYS = 60;
// Plafond de sessions machine en vigueur pendant l'historique.
export const HIST_CEILING = 6;
// Jour de référence des données simulées (cohérent avec NOW_LABEL de mock.ts).
export const HIST_TODAY = Date.UTC(2026, 9, 28);
export const HIST_NOW_MIN = 10 * 60 + 30;

let seed = 7;
const R = () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296;
const gauss = () => Math.sqrt(-2 * Math.log(1 - R())) * Math.cos(2 * Math.PI * R());
const pickW = <K extends string>(w: Record<K, number>): K => {
  const total = Object.values<number>(w).reduce((a, b) => a + b, 0);
  let r = R() * total;
  let last = Object.keys(w)[0] as K;
  for (const k of Object.keys(w) as K[]) { last = k; r -= w[k]; if (r < 0) return k; }
  return last;
};

type Profile = { w: number; cost: number; dur: number; cloud: number; mix: Record<Model, number>; fail: Record<Model, number>; task: boolean };
const PROFILES: Record<Activity, Profile> = {
  cadrage: { w: 0.12, cost: 0.65, dur: 25, cloud: 0.1, mix: { opus: 0.1, sonnet: 0.75, haiku: 0.15 }, fail: { opus: 0.05, sonnet: 0.06, haiku: 0.1 }, task: true },
  production: { w: 0.26, cost: 0.58, dur: 95, cloud: 0.3, mix: { opus: 0.62, sonnet: 0.33, haiku: 0.05 }, fail: { opus: 0.07, sonnet: 0.075, haiku: 0.16 }, task: true },
  review: { w: 0.16, cost: 0.78, dur: 35, cloud: 0.35, mix: { opus: 0.5, sonnet: 0.45, haiku: 0.05 }, fail: { opus: 0.06, sonnet: 0.06, haiku: 0.1 }, task: true },
  orchestration: { w: 0.08, cost: 3.9, dur: 120, cloud: 0.8, mix: { opus: 0.6, sonnet: 0.35, haiku: 0.05 }, fail: { opus: 0.19, sonnet: 0.2, haiku: 0.28 }, task: true },
  discussion: { w: 0.26, cost: 0.26, dur: 10, cloud: 0.4, mix: { opus: 0.25, sonnet: 0.5, haiku: 0.25 }, fail: { opus: 0.03, sonnet: 0.04, haiku: 0.05 }, task: false },
  moteur: { w: 0.12, cost: 0.39, dur: 3, cloud: 0.7, mix: { opus: 0.1, sonnet: 0.4, haiku: 0.5 }, fail: { opus: 0.03, sonnet: 0.04, haiku: 0.05 }, task: false },
};
const COST_FACTOR: Record<Model, number> = { opus: 5, sonnet: 1, haiku: 0.25 };
// Le quota pèse moins sur les gros modèles que le coût : abonnement, pas facture au token.
const QUOTA_FACTOR: Record<Model, number> = { opus: 0.72, sonnet: 0.9, haiku: 1.3 };
const MAX_TURNS = defaultLevers(HIST_CEILING).maxTurns;
// Les tâches de chaque contexte : l'identifiant avance avec le temps (une tâche dure un jour ou deux).
const TASKS: Record<string, { prefix: string; first: number; count: number }> = {
  self: { prefix: "si-", first: 100, count: 45 }, data: { prefix: "da-", first: 1, count: 21 }, tempo: { prefix: "te-", first: 1, count: 7 },
};

export function generateHistory(): HistSession[] {
  seed = 7;
  const out: HistSession[] = [];
  for (let d = 0; d < HISTORY_DAYS; d++) {
    const dow = new Date(HIST_TODAY - d * 864e5).getUTCDay();
    const weekend = dow === 0 || dow === 6;
    const n = Math.round((weekend ? 14 : 56) * (0.85 + R() * 0.3) * (d === 0 ? 0.4 : 1));
    const day: HistSession[] = [];
    for (let i = 0; i < n; i++) {
      const activity = pickW(Object.fromEntries(ACTIVITIES.map((a) => [a, PROFILES[a].w])) as Record<Activity, number>);
      const p = PROFILES[activity];
      const context = pickW({ self: 0.55, data: 0.28, tempo: 0.17 }) as Context;
      const t = TASKS[context]!;
      const task = p.task ? `${t.prefix}${String(t.first + Math.min(t.count - 1, Math.max(0, Math.floor(((HISTORY_DAYS - d) / HISTORY_DAYS) * t.count + (R() * 3 - 1.5))))).padStart(4, "0")}` : null;
      const where = R() < p.cloud ? "cloud" : "local";
      const model = pickW(p.mix);
      // Arrivées groupées : un pic le matin, un l'après-midi, quelques-unes dans la journée.
      const r = R();
      let arrival = weekend ? 600 + R() * 480 : r < 0.4 ? 630 + gauss() * 60 : r < 0.85 ? 900 + gauss() * 80 : 480 + R() * 720;
      arrival = Math.round(Math.min(1199, Math.max(480, arrival)));
      if (d === 0) arrival = Math.min(arrival, Math.round(480 + R() * (HIST_NOW_MIN - 480)));
      const durMin = Math.max(1, +(p.dur * (0.3 + R() * 1.4) * (where === "cloud" ? 1.2 : 1)).toFixed(1));
      // Pic d'échecs cloud : limite de débit, il y a 2-3 jours.
      const spike = where === "cloud" && (d === 2 || d === 3);
      const ok = R() > p.fail[model] + (where === "cloud" ? 0.03 : 0) + (spike ? 0.3 : 0);
      const maxTurns = MAX_TURNS[activity];
      let cause: FailCause | undefined;
      let turns = Math.round(maxTurns * (0.2 + R() * 0.35));
      if (!ok) {
        const w: Record<FailCause, number> = { "rate-limit": 0.04, timeout: 0.2, tool: 0.25, context: 0.18, permission: 0.1, turns: 0.12, cancelled: 0.12 };
        // Les runs d'orchestration et de production qui échouent bouclent souvent jusqu'au plafond de tours.
        if (activity === "orchestration") { w.turns = 1.1; w.context += 0.1; }
        if (activity === "production") w.turns = 0.3;
        if (spike) w["rate-limit"] = 3;
        cause = pickW(w);
        turns = cause === "turns" ? maxTurns : Math.round(maxTurns * (0.3 + R() * 0.6));
      }
      const full = p.cost * COST_FACTOR[model] * (0.6 + R() * 0.8) * (where === "cloud" ? 1.08 : 1);
      const cost = ok ? full : full * (0.35 + R() * 0.65);
      day.push({
        day: d, arrivalMin: arrival, context, task, activity, model, where, durMin, waitMin: 0, ok, ...(cause ? { cause } : {}),
        cost: +cost.toFixed(3), quota: +(cost * QUOTA_FACTOR[model] * (0.95 + R() * 0.1)).toFixed(3), turns, maxTurns,
      });
    }
    // Les sessions machine passent par la file du plafond de l'époque : l'attente en découle.
    out.push(...simulateQueue(day, HIST_CEILING).sessions);
  }
  return out;
}

export const history: HistSession[] = generateHistory();
