// Tests des agrégations de consommation : invariants (les groupes recomposent le total, la file respecte le plafond), pas des chiffres figés.
import assert from "node:assert/strict";
import test from "node:test";
import { history, HISTORY_DAYS, HIST_CEILING } from "../data/history.ts";
import { aggregate, dailySeries, delta, failureByActivity, failureCauses, groupHistory, inPeriod, modelMatrix, OTHERS, periods, placementByActivity, quantile, quotaDaily, quotaWindows, simulateQueue } from "./consumption.ts";
import { ACTIVITIES } from "./vocab.ts";
import type { HistSession } from "../data/types.ts";

const near = (a: number, b: number, eps = 1e-6) => assert.ok(Math.abs(a - b) < eps, `${a} ≉ ${b}`);

test("l'historique simulé couvre 60 jours, ≈ 55 sessions par jour ouvré, toutes les activités et les trois modèles", () => {
  assert.equal(Math.max(...history.map((s) => s.day)), HISTORY_DAYS - 1);
  const weekday = history.filter((s) => s.day > 0 && s.day < 8);
  assert.ok(history.length > 2000);
  assert.deepEqual(new Set(history.map((s) => s.activity)), new Set(ACTIVITIES));
  assert.equal(new Set(history.map((s) => s.model)).size, 3);
  assert.ok(weekday.length / 7 > 25);
  assert.ok(history.filter((s) => !s.ok).every((s) => s.cause), "un échec a toujours une cause");
});

test("regrouper : chaque dimension recompose le total (sessions, coût, quota)", () => {
  const total = aggregate(history);
  for (const by of ["context", "activity", "task"] as const) {
    const groups = groupHistory(history, by);
    assert.equal(groups.reduce((a, g) => a + g.n, 0), total.n);
    near(groups.reduce((a, g) => a + g.cost, 0), total.cost);
    near(groups.reduce((a, g) => a + g.quota, 0), total.quota);
    assert.deepEqual(groups.map((g) => g.cost), [...groups.map((g) => g.cost)].sort((a, b) => b - a), "triés par coût décroissant");
  }
});

test("regrouper par tâche : les plus petits sont rangés sous « autres », sans rien perdre", () => {
  const groups = groupHistory(history, "task", { top: 5 });
  assert.equal(groups.length, 6);
  assert.equal(groups.at(-1)!.key, OTHERS);
  near(groups.reduce((a, g) => a + g.cost, 0), aggregate(history).cost);
});

test("période : la précédente n'existe que si elle tient dans l'historique ; 90 j est borné à l'historique", () => {
  const p30 = periods(history, 30, HISTORY_DAYS);
  assert.ok(p30.hasPrev);
  assert.equal(p30.cur.length + p30.prev.length, history.length);
  assert.ok(p30.cur.every((s) => s.day < 30) && p30.prev.every((s) => s.day >= 30));
  const p90 = periods(history, 90, HISTORY_DAYS);
  assert.equal(p90.span, HISTORY_DAYS);
  assert.ok(!p90.hasPrev && p90.prev.length === 0);
  assert.equal(inPeriod(history, 7).length, history.filter((s) => s.day < 7).length);
});

test("delta : relatif, nul sans période de comparaison", () => {
  near(delta(120, 100)!, 0.2);
  near(delta(80, 100)!, -0.2);
  assert.equal(delta(5, 0), null);
});

test("série par jour : une colonne par jour, le total d'une colonne égale le coût du jour", () => {
  const cols = dailySeries(history, 14, "activity", "cost");
  assert.equal(cols.length, 14);
  assert.equal(cols[0]!.day, 13);
  assert.equal(cols.at(-1)!.day, 0);
  for (const c of cols) near(Object.values(c.vals).reduce((a, b) => a + b, 0), aggregate(history.filter((s) => s.day === c.day)).cost);
  const keyed = dailySeries(history, 14, "task", "quota", ["si-0140"]);
  assert.ok(keyed.every((c) => Object.keys(c.vals).every((k) => k === "si-0140" || k === OTHERS)));
});

test("quota : l'utilisé ne dépasse jamais la capacité, le non utilisé est le complément (sauf aujourd'hui, en cours)", () => {
  const days = quotaDaily(history, 30);
  for (const d of days) {
    assert.ok(d.used <= 100 + 1e-9 && d.unused >= 0);
    if (!d.partial) near(d.used + d.unused, 100);
    else assert.equal(d.unused, 0);
  }
  assert.ok(days.some((d) => d.unused > 40), "les week-ends laissent du quota inutilisé");
  const w = quotaWindows(history, 4, 3);
  assert.equal(w.length, 3);
  for (const x of w) { near(x.unusedPct, (x.capacity - x.used) / x.capacity); assert.ok(x.unusedPct >= 0 && x.unusedPct <= 1); assert.equal(x.toDay - x.fromDay, 6); }
});

const mk = (o: Partial<HistSession>): HistSession => ({ day: 1, arrivalMin: 600, context: "self", task: null, activity: "production", model: "sonnet", where: "local", durMin: 30, waitMin: 0, ok: true, cost: 1, quota: 1, turns: 10, maxTurns: 60, ...o });

test("file machine : une session attend exactement le temps qu'un slot se libère", () => {
  // Plafond 2 : deux sessions de 30 min arrivent à 10 h, la troisième à 10 h 10 attend 20 min, la quatrième (cloud) n'attend pas.
  const list = [mk({ arrivalMin: 600 }), mk({ arrivalMin: 600 }), mk({ arrivalMin: 610 }), mk({ arrivalMin: 610, where: "cloud" })];
  const q = simulateQueue(list, 2);
  assert.deepEqual(q.sessions.map((s) => s.waitMin), [0, 0, 20, 0]);
  assert.equal(q.waited, 1);
  near(q.meanWait, 20);
  assert.equal(list[2]!.waitMin, 0, "l'entrée n'est pas modifiée");
});

test("file machine : relever le plafond ne peut qu'alléger l'attente et le temps au plafond", () => {
  let prevWait = Infinity, prevCeil = Infinity;
  for (const ceiling of [3, 4, 6, 8, 10]) {
    const q = simulateQueue(history, ceiling);
    assert.ok(q.waitTotal <= prevWait + 1e-6 && q.atCeilingPct <= prevCeil + 1e-9, `plafond ${ceiling}`);
    assert.ok(q.sessions.every((s) => s.waitMin >= 0));
    prevWait = q.waitTotal; prevCeil = q.atCeilingPct;
  }
  // Le plafond de l'époque redonne les attentes enregistrées.
  assert.equal(simulateQueue(history, HIST_CEILING).waited, history.filter((s) => s.waitMin > 0).length);
});

test("placement, modèles et échecs : lignes par activité cohérentes avec le détail", () => {
  const cur = inPeriod(history, 30);
  const placement = placementByActivity(cur);
  assert.equal(placement.reduce((a, r) => a + r.n, 0), cur.length);
  assert.ok(placement.every((r) => r.cloudShare >= 0 && r.cloudShare <= 1));
  const m = modelMatrix(cur);
  for (const a of ACTIVITIES) near(Object.values(m[a]).reduce((s, c) => s + c.share, 0), 1);
  const fails = cur.filter((s) => !s.ok);
  assert.equal(failureCauses(cur).reduce((a, c) => a + c.n, 0), fails.length);
  near(failureCauses(cur).reduce((a, c) => a + c.cost, 0), aggregate(cur).failCost);
  assert.ok(failureByActivity(cur).every((r) => r.localRate >= 0 && r.cloudRate <= 1));
});

test("le pic d'échecs cloud « limite de débit » d'il y a 2-3 jours est bien dans les données", () => {
  const cloud = (days: (s: HistSession) => boolean) => history.filter((s) => s.where === "cloud" && days(s));
  const rate = (l: HistSession[]) => l.filter((s) => !s.ok).length / l.length;
  assert.ok(rate(cloud((s) => s.day === 2 || s.day === 3)) > 2 * rate(cloud((s) => s.day > 5)));
  const limited = history.filter((s) => s.cause === "rate-limit");
  assert.ok(limited.filter((s) => s.day === 2 || s.day === 3).length > limited.length / 3);
});

test("quantile", () => {
  assert.equal(quantile([], 0.5), 0);
  assert.equal(quantile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.95), 10);
  assert.equal(quantile([5], 0.1), 5);
});
