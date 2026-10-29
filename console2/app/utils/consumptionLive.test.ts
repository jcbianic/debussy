import { test } from "node:test";
import assert from "node:assert/strict";
import type { ConsumptionRow } from "../../contract/contract.ts";
import { aggregate, failureCauses, failureDaily, groupHistory, periods, recentFailures } from "./consumption.ts";
import { causeText, knowledge, liveToday, toHistRow } from "./consumptionLive.ts";

// Des lignes comme celles que `GET /api/consumption` renvoie aujourd'hui : un journal d'avant (tout « inconnu », parfois sans coût),
// une session enrichie (modèle « default », lieu connu, attente et coût mesurés), une fin anormale « exit-code », une « aborted », un build déplacé.
const old: ConsumptionRow = { day: "2026-10-28", arrivedAt: "2026-10-28T09:00:00.000Z", context: "self", task: "t1", activity: "inconnu" as never, model: "inconnu", place: "inconnu", durationMs: 120_000, outcome: "ok" };
const rich: ConsumptionRow = { day: "2026-10-29", arrivedAt: "2026-10-29T08:00:00.000Z", context: "self", task: "t2", activity: "production", model: "default", place: "local", durationMs: 600_000, queuedMs: 90_000, outcome: "ok", costUsd: 0.5, quota: { fiveHour: 12 }, turns: 7 };
const exit: ConsumptionRow = { ...old, task: "t3", outcome: "failed", cause: "exit-code", costUsd: 2 };
const aborted: ConsumptionRow = { ...old, task: "t4", outcome: "failed", cause: "aborted" };
const moved: ConsumptionRow = { ...old, task: "t5", outcome: "failed", cause: "relocated", costUsd: 1 };
const NOW = new Date(2026, 9, 29, 12, 0).getTime();

test("conversion : un coût ou une attente absents le restent (jamais 0), « inconnu » reste « inconnu », le quota de la sonde n'est pas repris", () => {
  const a = toHistRow(old, NOW), b = toHistRow(rich, NOW);
  assert.deepEqual([a.cost, a.waitMin, a.model, a.where, a.activity], [undefined, undefined, "inconnu", "inconnu", "inconnu"]);
  assert.equal("cost" in a, false); assert.equal("waitMin" in a, false);
  assert.deepEqual([b.cost, b.waitMin, b.model, b.where, b.activity, b.turns, b.durMin], [0.5, 1.5, "default", "local", "production", 7, 10]);
  assert.equal(b.quota, undefined, "la dernière sonde du compte n'est pas la consommation de la session");
});
test("conversion : une session arrêtée ou déplacée n'est pas un échec ; la cause reste la chaîne du cœur", () => {
  const rows = [exit, aborted, moved, { ...old, outcome: "stopped" as const, cause: "stopped" }].map((r) => toHistRow(r, NOW));
  assert.deepEqual(rows.map((r) => [r.ok, r.stopped ?? false, r.cause]), [[false, false, "exit-code"], [false, false, "aborted"], [false, true, "relocated"], [false, true, "stopped"]]);
  const a = aggregate(rows);
  assert.deepEqual([a.n, a.fail, a.stopped, a.failCost, a.costed], [4, 2, 2, 2, 2], "seuls exit-code et aborted sont des échecs ; le coût d'un échec est celui qui est connu");
  assert.deepEqual(recentFailures(rows).map((r) => r.cause).sort(), ["aborted", "exit-code"]);
});
test("jour local : la différence de jours calendaires locaux, à cheval sur minuit, indépendante de l'heure d'été", () => {
  const at = (y: number, m: number, d: number, h: number, mi: number) => new Date(y, m, d, h, mi).toISOString();
  const row = (arrivedAt: string): ConsumptionRow => ({ ...old, arrivedAt });
  assert.equal(toHistRow(row(at(2026, 9, 29, 0, 5)), NOW).day, 0);
  assert.equal(toHistRow(row(at(2026, 9, 28, 23, 55)), NOW).day, 1);
  assert.equal(toHistRow(row(at(2026, 9, 29, 0, 5)), NOW).arrivalMin, 5);
  // passage à l'heure d'hiver (26 → 25 oct. 2026 selon le fuseau) : toujours un nombre entier de jours
  const now2 = new Date(2026, 9, 27, 12, 0).getTime();
  assert.equal(toHistRow(row(at(2026, 9, 24, 12, 0)), now2).day, 3);
  assert.equal(toHistRow(row(at(2026, 9, 29, 12, 0)), NOW).day, 0);
  assert.equal(toHistRow(row(at(2026, 9, 30, 8, 0)), NOW).day, 0, "jamais négatif");
  assert.equal(liveToday(NOW), Date.UTC(2026, 9, 29));
});
test("agrégat : le coût connu seul est additionné, avec le nombre de sessions qui en ont un ; l'attente absente n'est pas une attente nulle", () => {
  const a = aggregate([old, rich, exit, aborted].map((r) => toHistRow(r, NOW)));
  assert.deepEqual([a.n, a.cost, a.costed, a.waitKnown, a.waited, a.waitTotal], [4, 2.5, 2, 1, 1, 1.5]);
});
test("causes : celles du cœur, telles quelles, avec leur libellé ; une cause inconnue de la table s'affiche brute", () => {
  const rows = [exit, exit, aborted, moved, { ...old, outcome: "failed" as const, cause: "dispatch-failed" }, { ...old, outcome: "failed" as const, cause: "truc-nouveau" }].map((r) => toHistRow(r, NOW));
  const c = failureCauses(rows);
  assert.deepEqual(c.map((x) => [x.cause, x.n]), [["exit-code", 2], ["aborted", 1], ["dispatch-failed", 1], ["truc-nouveau", 1]], "relocated n'est pas une panne");
  assert.equal(c[0]!.cost, 4); assert.equal(c[0]!.costed, 2);
  assert.deepEqual([causeText("exit-code"), causeText("timeout"), causeText("tool"), causeText("truc-nouveau")], ["Code de sortie non nul", "Délai dépassé", "Erreur d'outil", "truc-nouveau"]);
});
test("regroupement : « inconnu » forme un groupe à part, jamais rangé dans une activité", () => {
  const g = groupHistory([old, rich, exit].map((r) => toHistRow(r, NOW)), "activity");
  assert.deepEqual(g.map((x) => [x.key, x.n]).sort(), [["inconnu", 2], ["production", 1]]);
});
test("période : deux jours d'historique ne permettent pas la comparaison à la période précédente", () => {
  const rows = [old, rich].map((r) => toHistRow(r, NOW));
  const p = periods(rows, 7, 2);
  assert.deepEqual([p.span, p.hasPrev, p.cur.length, p.prev.length], [2, false, 2, 0]);
});
test("échecs par jour : les sessions arrêtées ne comptent ni au numérateur ni au dénominateur", () => {
  const rows = [{ ...old, place: "local" as const }, { ...exit, place: "local" as const }, { ...moved, place: "local" as const }].map((r) => toHistRow(r, NOW));
  const d = failureDaily(rows, 3, 3).at(-1)!;
  assert.equal(d.local, 0.5, "1 échec sur 2 sessions non arrêtées (jour du 28 : day 1, fenêtre de 3 jours)");
});
test("connaissance : combien de lignes disent leur modèle, lieu, activité, coût et attente", () => {
  const k = knowledge([old, rich, exit].map((r) => toHistRow(r, NOW)));
  assert.deepEqual(k, { n: 3, model: 1, place: 1, activity: 1, cost: 2, wait: 1 });
});
