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

const by_type = [
  { type: "m", label: "Moyenne", cards: 3, cost_median_usd: 1.8, cost_target_usd: 2, lead_median_s: 7200, lead_target_s: 3600 },
  { type: "s", label: "Petite", cards: 0, cost_median_usd: null, cost_target_usd: 1, lead_median_s: null, lead_target_s: null },
];

test("a board that sets targets shows « Par type » under its facts: each median beside its target, over it marked, no target titled", async () => {
  const { find, findAll } = await mount(StatsFacts, { stats: { ...stats, by_type } });
  assert.equal(findAll("dl dt").length, 9);
  assert.equal(find("table"), null);   // each type is a block, its cost and its lead stacked: nothing to cut at the rail's width
  const rows = findAll("[data-test=board-stats-types] > li").map((li) => [li.querySelector("b")!.textContent, ...[...li.querySelectorAll(".board-types__row")].map((r) => r.textContent!.replace(/\s+/g, " ").trim())]);
  assert.deepEqual(rows, [["Moyenne", "Coût$1.80 / $2.00", "Délai2 h 00 / 1 h 00"], ["Petite", "Coût—", "Délai—"]]);
  const marked = findAll("[data-test=board-stats-types] [data-miss]");
  assert.deepEqual(marked.map((c) => c.textContent), ["2 h 00 / 1 h 00"]);   // the cost is under its target
  assert.ok(find("[data-test=board-stats-types]"));
});

test("a median with no target shows its target « — », titled", async () => {
  const { find } = await mount(StatsFacts, { stats: { ...stats, by_type: [{ ...by_type[0]!, cost_target_usd: null }] } });
  const cell = find("[data-test=board-stats-types] .board-types__row span")!;
  assert.deepEqual([cell.textContent, cell.getAttribute("title")], ["$1.80 / —", "sans cible"]);
});

test("a board with no targets draws its facts and nothing more", async () => {
  const { find, findAll } = await mount(StatsFacts, { stats: { ...stats, by_type: [] } });
  assert.equal(find("[data-test=board-stats-types]"), null);
  assert.equal(find("table"), null);
  assert.equal(findAll("dl dt").length, 9);
});
