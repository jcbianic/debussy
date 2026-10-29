// Recommandations calculées sur l'historique : chacune porte le changement de levier à appliquer et son effet chiffré.
// Elles disparaissent d'elles-mêmes une fois le levier changé (le calcul tient compte de la valeur en vigueur).
import type { Activity, HistSession, Model } from "../data/types.ts";
import { aggregate, modelMatrix, quantile, rate, simulateQueue } from "./consumption.ts";
import { nf, pct, usd, dur } from "./format.ts";
import { ACTIVITIES, ACTIVITY_LABEL, MODEL_LABEL, type Levers, type Place } from "./vocab.ts";

export type LeverChange =
  | { lever: "maxRunning"; value: number }
  | { lever: "model"; activity: Activity; value: Model }
  | { lever: "placement"; activity: Activity; value: Place }
  | { lever: "maxTurns"; activity: Activity; value: number };

export type Recommendation = {
  id: string;
  kind: "model" | "ceiling" | "cloud-short" | "turns";
  title: string;
  detail: string;
  // Aperçu de l'effet, chiffré sur la période affichée.
  effect: string;
  change: LeverChange;
};

// Du plus cher au moins cher.
const BY_PRICE: Model[] = ["opus", "sonnet", "haiku"];
// Seuils : un échantillon trop petit ne justifie pas un conseil.
export const MIN_SAMPLE = 10;
const SHORT_CLOUD_MIN = 4;

// Applique un changement de levier à une copie des leviers (pur : la console l'utilise pour « Appliquer »).
export function withChange(levers: Levers, c: LeverChange): Levers {
  const next = structuredClone(levers);
  if (c.lever === "maxRunning") next.maxRunning = c.value;
  else if (c.lever === "model") next.model[c.activity] = c.value;
  else if (c.lever === "placement") next.placement[c.activity] = c.value;
  else next.maxTurns[c.activity] = c.value;
  return next;
}

export function recommend(list: HistSession[], levers: Levers): Recommendation[] {
  const out: Recommendation[] = [];
  const matrix = modelMatrix(list);

  // 1. Modèle par défaut trop cher pour l'activité : le modèle moins cher réussit autant.
  for (const activity of ACTIVITIES) {
    const current = levers.model[activity];
    const cheaper = BY_PRICE[BY_PRICE.indexOf(current) + 1];
    if (!cheaper) continue;
    const hi = matrix[activity][current], lo = matrix[activity][cheaper];
    if (hi.n < MIN_SAMPLE || lo.n < MIN_SAMPLE || hi.share < 0.2) continue;
    if (lo.successRate < hi.successRate - 0.04 || hi.costPerSuccess < 1.5 * lo.costPerSuccess) continue;
    // Hypothèse : 70 % des sessions du modèle cher basculent (les autres ont une raison de rester).
    const saving = 0.7 * hi.n * (hi.avgCost - lo.avgCost);
    out.push({
      id: `model-${activity}`, kind: "model", change: { lever: "model", activity, value: cheaper },
      title: `${ACTIVITY_LABEL[activity]} : ${MODEL_LABEL[current]} coûte ${nf(hi.costPerSuccess / lo.costPerSuccess, 1)} fois plus que ${MODEL_LABEL[cheaper]}`,
      detail: `${MODEL_LABEL[cheaper]} réussit ${pct(lo.successRate)} des sessions contre ${pct(hi.successRate)} pour ${MODEL_LABEL[current]} (${usd(lo.costPerSuccess)} contre ${usd(hi.costPerSuccess)} par session réussie).`,
      effect: `≈ −${usd(saving, 0)} sur la période si 70 % des ${hi.n} sessions ${MODEL_LABEL[current]} passent sur ${MODEL_LABEL[cheaper]}.`,
    });
  }

  // 2. Plafond machine atteint souvent, avec une attente subie : on rejoue la file avec un plafond plus haut.
  const local = list.filter((s) => s.where === "local");
  const now = simulateQueue(list, levers.maxRunning);
  if (levers.maxRunning <= 10 && now.atCeilingPct >= 0.04 && rate(now.waited, local.length) >= 0.08) {
    const to = levers.maxRunning + 2, after = simulateQueue(list, to);
    out.push({
      id: "ceiling", kind: "ceiling", change: { lever: "maxRunning", value: to },
      title: `Plafond de ${levers.maxRunning} sessions atteint ${pct(now.atCeilingPct)} des heures ouvrées`,
      detail: `${now.waited} sessions machine (${pct(rate(now.waited, local.length))}) ont attendu en file, ${dur(now.meanWait)} en moyenne. Autre voie : déplacer les activités concernées vers le cloud.`,
      effect: `Plafond ${levers.maxRunning} → ${to} : attente cumulée ${dur(now.waitTotal)} → ${dur(after.waitTotal)}, plafond atteint ${pct(after.atCeilingPct)} du temps. À vérifier : la pression CPU et mémoire.`,
    });
  }

  // 3. Sessions cloud très courtes qui devraient tourner sur la machine.
  for (const activity of ACTIVITIES) {
    if (levers.placement[activity] === "machine") continue;
    const cloud = list.filter((s) => s.activity === activity && s.where === "cloud");
    const short = cloud.filter((s) => s.durMin < SHORT_CLOUD_MIN);
    if (cloud.length < 15 || rate(short.length, cloud.length) < 0.5) continue;
    out.push({
      id: `cloud-short-${activity}`, kind: "cloud-short", change: { lever: "placement", activity, value: "machine" },
      title: `${ACTIVITY_LABEL[activity]} : ${pct(rate(short.length, cloud.length))} des sessions cloud durent moins de ${SHORT_CLOUD_MIN} min`,
      detail: `${short.length} sessions sur ${cloud.length} : trop courtes pour justifier un démarrage cloud.`,
      effect: `${short.length} sessions (${usd(aggregate(short).cost)} de budget cloud) passeraient sur la machine. Placement par défaut : ${levers.placement[activity] === "cloud" ? "cloud" : "auto"} → machine.`,
    });
  }

  // 4. Tours max trop hauts : l'activité échoue en bouclant, les réussites finissent bien avant le plafond.
  for (const activity of ACTIVITIES) {
    const all = list.filter((s) => s.activity === activity);
    const fails = all.filter((s) => !s.ok);
    const cap = levers.maxTurns[activity];
    if (fails.length < MIN_SAMPLE || rate(fails.length, all.length) < 0.1) continue;
    const looping = fails.filter((s) => s.turns >= s.maxTurns * 0.95);
    if (rate(looping.length, fails.length) < 0.3) continue;
    const p95 = quantile(all.filter((s) => s.ok).map((s) => s.turns), 0.95);
    const to = Math.ceil((p95 * 1.25) / 5) * 5;
    if (to >= cap) continue;
    const saving = fails.reduce((a, s) => a + (s.turns > to ? (s.cost * (s.turns - to)) / s.turns : 0), 0);
    out.push({
      id: `turns-${activity}`, kind: "turns", change: { lever: "maxTurns", activity, value: to },
      title: `${ACTIVITY_LABEL[activity]} : ${pct(rate(looping.length, fails.length))} des échecs tournent jusqu'au plafond de tours`,
      detail: `Taux d'échec ${pct(rate(fails.length, all.length))} ; 95 % des réussites finissent en ${Math.round(p95)} tours ou moins, pour un plafond à ${cap}.`,
      effect: `Tours max ${cap} → ${to} : ≈ −${usd(saving, 0)} d'échecs sur la période, aucune session réussie coupée.`,
    });
  }
  return out;
}
