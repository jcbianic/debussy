import { test } from "node:test";
import assert from "node:assert/strict";
import { healthOf, incidentGroups, WAIT_THRESHOLDS } from "./homeHealth.ts";
import type { IncidentView, StatsView } from "../../contract/contract.ts";

const MIN = 60_000;
const HOUR = 60 * MIN;

const stats = (o: Partial<StatsView> = {}): StatsView => ({
  windowDays: 30, delivered: { count: 23, meanMs: 17 * MIN, medianMs: 17 * MIN }, targetDeliveryMs: 15 * MIN,
  rejected: 3, reverted: 1, waitingMs: { verdict: 41 * HOUR }, ...o,
});

test("WAIT_THRESHOLDS : les défauts du cœur, 2 h par jour et 8 h par semaine", () => {
  assert.deepEqual(WAIT_THRESHOLDS, { dayMs: 2 * HOUR, weekMs: 8 * HOUR });
});

test("healthOf : sans stats, rien à afficher", () => {
  assert.equal(healthOf(undefined), null);
});

test("healthOf : la médiane se compare à la cible, strictement", () => {
  assert.deepEqual(healthOf(stats())!.median, { min: 17, targetMin: 15, over: true });
  assert.equal(healthOf(stats({ delivered: { count: 5, meanMs: null, medianMs: 15 * MIN } }))!.median!.over, false);
});

test("healthOf : sans médiane (rien de livré), pas de jauge", () => {
  const h = healthOf(stats({ delivered: { count: 0, meanMs: null, medianMs: null } }))!;
  assert.equal(h.median, undefined);
});

test("healthOf : 41 h d'attente sur 30 j font 82 min par jour (sous le seuil) et 574 min par semaine (au-dessus)", () => {
  const h = healthOf(stats())!;
  assert.equal(h.windowDays, 30);
  assert.equal(h.waits.length, 1);
  const w = h.waits[0]!;
  assert.equal(w.cause, "verdict");
  assert.equal(w.label, "Attente du verdict");
  assert.equal(Math.round(w.perDayMin), 82);
  assert.equal(Math.round(w.perWeekMin), 574);
  assert.equal(w.overDay, false);
  assert.equal(w.overWeek, true);
});

test("healthOf : un seuil pile atteint n'est pas dépassé", () => {
  const exact = healthOf(stats({ windowDays: 7, waitingMs: { verdict: 8 * HOUR } }))!.waits[0]!;
  assert.equal(exact.overWeek, false);
  assert.equal(healthOf(stats({ windowDays: 7, waitingMs: { verdict: 8 * HOUR + 1 } }))!.waits[0]!.overWeek, true);
});

test("healthOf : les seuils peuvent être donnés", () => {
  const w = healthOf(stats(), { dayMs: 60 * MIN, weekMs: 10 * HOUR })!.waits[0]!;
  assert.equal(w.overDay, true);
  assert.equal(w.overWeek, false);
});

test("healthOf : une cause inconnue garde sa clé brute", () => {
  const h = healthOf(stats({ waitingMs: { quota: 3 * HOUR } }))!;
  assert.equal(h.waits[0]!.cause, "quota");
  assert.equal(h.waits[0]!.label, "quota");
});

test("healthOf : les compteurs à 0 sont omis, les autres gardent leur libellé", () => {
  const h = healthOf(stats({ rejected: 0, reverted: 1 }))!;
  assert.deepEqual(h.counters, [{ label: "livrées", n: 23 }, { label: "annulée après atterrissage", n: 1 }]);
  assert.deepEqual(healthOf(stats({ delivered: { count: 0, meanMs: null, medianMs: null }, rejected: 0, reverted: 0 }))!.counters, []);
});

test("healthOf : les livraisons non publiées comptent quand le cœur sait les mesurer", () => {
  const h = healthOf(stats({ unpublished: 2 }))!;
  assert.deepEqual(h.counters.at(-1), { label: "non publiées", n: 2 });
});

test("healthOf : une fenêtre de 0 jour ne donne aucune attente", () => {
  assert.deepEqual(healthOf(stats({ windowDays: 0 }))!.waits, []);
});

const inc = (type: IncidentView["type"], task: string): Pick<IncidentView, "type" | "task"> => ({ type, task });
const cards = [
  { task: "si-1", step: "framing" }, { task: "si-2", step: "building" }, { task: "si-3", step: "delivered" },
  { task: "si-4", step: "rejected" }, { task: "si-5", step: "closed" }, { task: "si-6", step: "review" }, { task: "si-7", step: "landing" },
];

test("incidentGroups : un groupe par type, dans un ordre fixe, sans groupe vide", () => {
  const g = incidentGroups([inc("repeated-test-failure", "si-2"), inc("framing-iterations", "si-1")], cards);
  assert.deepEqual(g.map((x) => x.type), ["framing-iterations", "repeated-test-failure"]);
  assert.equal(g[0]!.title, "Cadrage en boucle");
  assert.equal(g[1]!.title, "Tests en échec répétés");
  assert.deepEqual(incidentGroups([], cards), []);
});

test("incidentGroups : « en cours » = carte encore vivante ; livrée, rejetée, fermée ou absente = ancien", () => {
  const [g] = incidentGroups([inc("slow-delivery", "si-2"), inc("slow-delivery", "si-3"), inc("slow-delivery", "si-4"), inc("slow-delivery", "si-5"), inc("slow-delivery", "si-9")], cards);
  assert.deepEqual(g!.current, { n: 1, tasks: ["si-2"] });
  assert.equal(g!.past, 4);
});

test("incidentGroups : les tâches sont dédoublonnées et trois au plus sont nommées", () => {
  const [g] = incidentGroups([inc("framing-iterations", "si-1"), inc("framing-iterations", "si-1"), inc("framing-iterations", "si-2"), inc("framing-iterations", "si-6"), inc("framing-iterations", "si-7")], cards);
  assert.equal(g!.current.n, 4);
  assert.deepEqual(g!.current.tasks, ["si-1", "si-2", "si-6"]);
  assert.equal(g!.past, 0);
});
