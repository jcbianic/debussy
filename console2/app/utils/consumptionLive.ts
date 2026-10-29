// Les lignes de consommation du cœur (`GET /api/consumption`, ADR 0009) converties en lignes d'historique de la console. Pures :
// l'horloge est passée en paramètre. Rien n'est inventé : « inconnu » reste « inconnu », un coût ou une attente absents le restent
// (jamais 0), la cause reste la chaîne du cœur, et une session arrêtée ou déplacée n'est pas un échec.
import type { ConsumptionRow } from "../../contract/contract.ts";
import type { FailCause, HistRow } from "../data/types.ts";
import { CAUSE_LABEL } from "./vocab.ts";

const DAY = 864e5;
// Minuit local d'un instant, exprimé en UTC (les composantes locales posées en UTC) : une différence de deux de ces valeurs est un
// nombre entier de jours, que le passage à l'heure d'été ou d'hiver ne fausse pas.
const localDayUtc = (ms: number) => { const d = new Date(ms); return Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()); };
// Le jour d'affichage de la console : `Date.UTC(an, mois, jour)` du jour LOCAL (compatible avec `dayLabel`).
export const liveToday = (nowMs: number) => localDayUtc(nowMs);

// Ce que le cœur dit d'une fin anormale (`causeOf`, ADR 0009), en clair. Une cause inconnue de cette table s'affiche telle quelle.
const CAUSE_LABELS: Record<string, string> = {
  "exit-code": "Code de sortie non nul", aborted: "Interrompue", timeout: "Délai dépassé", "dispatch-failed": "Envoi au cloud échoué",
  "invalid-result": "Résultat cloud invalide", "not-fast-forward": "Branche cloud non fusionnable", "refused-main": "Refusée sur main",
  stopped: "Arrêtée", relocated: "Déplacée", error: "Erreur",
};
export const liveCauseLabel = (cause: string) => CAUSE_LABELS[cause] ?? cause;
// Le libellé d'une cause, du vocabulaire de la console (données simulées) ou du cœur ; sinon la chaîne brute.
export const causeText = (cause: string) => (cause in CAUSE_LABEL ? CAUSE_LABEL[cause as FailCause] : liveCauseLabel(cause));

export function toHistRow(row: ConsumptionRow, nowMs: number): HistRow {
  const at = Date.parse(row.arrivedAt), d = new Date(at);
  // `relocated` : un build déplacé de la machine au cloud (ADR 0010), pas une panne.
  const stopped = row.outcome === "stopped" || row.cause === "relocated";
  return {
    day: Math.max(0, Math.round((localDayUtc(nowMs) - localDayUtc(at)) / DAY)),
    arrivalMin: d.getHours() * 60 + d.getMinutes(),
    context: row.context,
    task: row.task === "" ? null : row.task,
    activity: row.activity,
    model: row.model,
    where: row.place,
    durMin: row.durationMs / 60_000,
    ...(row.queuedMs === undefined ? {} : { waitMin: row.queuedMs / 60_000 }),
    ok: row.outcome === "ok",
    ...(stopped ? { stopped: true } : {}),
    ...(row.cause === undefined ? {} : { cause: row.cause }),
    ...(row.costUsd === undefined ? {} : { cost: row.costUsd }),
    ...(row.turns === undefined ? {} : { turns: row.turns }),
    // `quota` n'est pas repris : c'est la dernière sonde du compte (en %), pas ce que cette session a consommé.
  };
}

// Ce que les lignes savent : combien ont un modèle, un lieu, une activité, un coût, une attente. Pour le dire à côté des chiffres.
export type Knowledge = { n: number; model: number; place: number; activity: number; cost: number; wait: number };
export function knowledge(rows: Pick<HistRow, "model" | "where" | "activity" | "cost" | "waitMin">[]): Knowledge {
  const k: Knowledge = { n: rows.length, model: 0, place: 0, activity: 0, cost: 0, wait: 0 };
  for (const r of rows) {
    if (r.model !== "inconnu") k.model += 1;
    if (r.where !== "inconnu") k.place += 1;
    if (r.activity !== "inconnu") k.activity += 1;
    if (r.cost !== undefined) k.cost += 1;
    if (r.waitMin !== undefined) k.wait += 1;
  }
  return k;
}
