import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardStats } from "../../utils/boardStats.ts";
import StatsFacts from "./StatsFacts.vue";

const stats: BoardStats = {
  board: "flux", cost_24h_usd: 1.5, cost_7d_usd: 4, cost_usd: 12.345, budget_per_card_usd: 2, delivery_median_s: 7500, failure_rate: 0.25,
  delivered: 3, failed: 1, running: 2, by_type: [],
};

test("the figures are worded: money in dollars, the delivery as a duration, the rate in percent", async () => {
  const { findAll } = await mount(StatsFacts, { stats });
  const facts = Object.fromEntries(findAll("dl dt").map((dt) => [dt.textContent, dt.nextElementSibling!.textContent]));
  assert.deepEqual(facts, {
    "Coût 24 h": "$1.50", "Coût 7 j": "$4.00", "Coût total": "$12.35", "Par carte terminée": "$2.00",
    "Livraison médiane (30 j)": "2 h 05", "Taux d'échec (30 j)": "25 %", "Réussies": "3", "Échouées": "1", "En cours": "2",
  });
});

test("what has nothing to be drawn from shows « — », and no read yet says so", async () => {
  const empty = { ...stats, budget_per_card_usd: null, delivery_median_s: null, failure_rate: null, cost_24h_usd: 0, delivered: 0, failed: 0, running: 0 };
  const { findAll, find } = await mount(StatsFacts, { stats: empty });
  const values = findAll("dl dd").map((dd) => dd.textContent);
  assert.deepEqual(values.slice(3, 6), ["—", "—", "—"]);
  assert.equal(values[0], "$0.00");
  const none = await mount(StatsFacts, { stats: null });
  assert.equal(none.find("[data-test=board-stats-none]")!.textContent, "Chiffres pas encore lus.");
  assert.equal(find("[data-test=board-stats-none]"), null);
});

const none = { median: null, low: null, high: null, n: 0, kind: "" as const, short: false, need: 8, count: 0, points: [] };
const by_type = [
  { type: "m", label: "Moyenne", cards: 3, cost: { median: 1.8, low: null, high: 2, n: 0, kind: "target" as const, short: false, need: 8, count: 1, points: [{ card: 3, value: 1.8, side: "below" as const, out: false, latest: true }] }, lead: { ...none, median: 7200, count: 1, points: [{ card: 3, value: 7200, side: "" as const, out: false, latest: true }] } },
  { type: "s", label: "Petite", cards: 0, cost: none, lead: none },
];

test("a board shows « Par type » under its facts, a cell per cost and per lead: the median, the range in words, the points; a type with no card says so", async () => {
  const { find, findAll } = await mount(StatsFacts, { stats: { ...stats, by_type } });
  assert.equal(findAll("dl dt").length, 9);
  assert.equal(find("table"), null);   // each type is a block, its cost and its lead stacked: nothing to cut at the rail's width
  const rows = findAll("[data-test=board-stats-types] > li").map((li) => [li.querySelector("b")!.textContent, ...[...li.querySelectorAll("[data-test=type-spread]")].map((c) => c.querySelector("[data-test=type-median]")!.textContent + " " + c.querySelector("[data-test=type-range]")!.textContent)]);
  assert.deepEqual(rows, [["Moyenne", "$1.80 cible ≤ $2.00", "2 h 00 non suivie"], ["Petite", "— non suivie", "— non suivie"]]);
  assert.equal(findAll("[data-test=type-points] li").length, 2);
  assert.equal(findAll("[data-test=type-none]").length, 2);
  assert.equal(find("[data-miss]"), null);
});

test("a board with no type draws its facts and nothing more", async () => {
  const { find, findAll } = await mount(StatsFacts, { stats: { ...stats, by_type: [] } });
  assert.equal(find("[data-test=board-stats-types]"), null);
  assert.equal(find("table"), null);
  assert.equal(findAll("dl dt").length, 9);
});
