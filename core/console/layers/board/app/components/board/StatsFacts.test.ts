import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import StatsFacts from "./StatsFacts.vue";

const stats = {
  board: "flux", cost_24h_usd: 1.5, cost_7d_usd: 4, cost_usd: 12.345, budget_per_card_usd: 2, delivery_median_s: 7500, failure_rate: 0.25,
  delivered: 3, failed: 1, running: 2,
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
