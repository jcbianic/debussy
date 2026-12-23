import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import type { BoardStats } from "../../utils/boardStats.ts";
import StatsFacts from "./StatsFacts.vue";

const stats: BoardStats = {
  board: "flux", cost_24h_usd: 1.5, cost_7d_usd: 4, cost_usd: 12.345, budget_per_card_usd: 2, delivery_median_s: 7500, failure_rate: 0.25,
  delivered: 3, failed: 1, running: 2, ended_30d: 4, failed_30d: 1, by_type: [],
};

test("the figures are worded: money in dollars, the delivery as a duration, the rate in percent", async () => {
  const { findAll } = await mount(StatsFacts, { stats });
  const facts = Object.fromEntries(findAll("dl dt").map((dt) => [dt.textContent, dt.nextElementSibling!.textContent]));
  assert.deepEqual(facts, {
    "Coût 24 h": "1,50\u00a0$US", "Coût 7 j": "4,00\u00a0$US", "Coût total": "12,35\u00a0$US", "Par carte terminée": "2,00\u00a0$US",
    "Livraison médiane (30 j)": "2 h 05 min", "Échec (30 j)": "1 carte sur 4 terminées", "Cartes": "3 livrées · 1 en échec · 2 ouvertes",
  });
});

test("what has nothing to be drawn from shows « — », and no read yet says so", async () => {
  const empty = { ...stats, budget_per_card_usd: null, delivery_median_s: null, failure_rate: null, ended_30d: 0, failed_30d: 0, cost_24h_usd: 0, delivered: 0, failed: 0, running: 0 };
  const { findAll, find } = await mount(StatsFacts, { stats: empty });
  const values = findAll("dl dd").map((dd) => dd.textContent);
  assert.deepEqual(values.slice(3, 6), ["—", "—", "—"]);
  assert.equal(values[0], "0,00\u00a0$US");
  const none = await mount(StatsFacts, { stats: null });
  assert.equal(none.find("[data-test=board-stats-none]")!.textContent, "Chiffres pas encore lus.");
  assert.equal(find("[data-test=board-stats-none]"), null);
});

const none = { median: null, low: null, high: null, n: 0, kind: "" as const, short: false, need: 8, count: 0, points: [] };
const by_type = [
  { type: "m", label: "Moyenne", cards: 3, cost: { median: 1.8, low: null, high: 2, n: 0, kind: "target" as const, short: false, need: 8, count: 1, points: [{ card: 3, title: "Carte 3", value: 1.8, side: "below" as const, out: false, latest: true }] }, lead: { ...none, median: 7200, count: 1, points: [{ card: 3, title: "Carte 3", value: 7200, side: "" as const, out: false, latest: true }] } },
  { type: "s", label: "Petite", cards: 0, cost: none, lead: none },
];

test("a board shows « Par type » under its facts, a cell per cost and per lead: the median, the range in words, the points; a type with no card says so", async () => {
  const { find, findAll } = await mount(StatsFacts, { stats: { ...stats, by_type } });
  assert.equal(findAll("dl dt").length, 7);
  assert.equal(find("table"), null);
  const rows = findAll("[data-test=board-stats-types] > li").map((li) => [li.querySelector("b")!.textContent, ...[...li.querySelectorAll("[data-test=type-spread]")].map((c) => c.querySelector("[data-test=type-median]")!.textContent + " " + c.querySelector("[data-test=type-range]")!.textContent)]);
  assert.deepEqual(rows, [["Moyenne", "1,80\u00a0$US cible ≤ 2,00\u00a0$US", "2 h pas de cible Cibles"], ["Petite", "— pas de cible Cibles", "— pas de cible Cibles"]]);
  assert.equal(findAll("[data-test=type-points] li").length, 2);
  assert.equal(findAll("[data-test=type-none]").length, 2);
  assert.equal(find("[data-miss]"), null);
});

test("a board with no type draws its facts and nothing more", async () => {
  const { find, findAll } = await mount(StatsFacts, { stats: { ...stats, by_type: [] } });
  assert.equal(find("[data-test=board-stats-types]"), null);
  assert.equal(find("table"), null);
  assert.equal(findAll("dl dt").length, 7);
});

test("a measure no target holds says so with a way to the board's targets, and its points stand between their least and their most", async () => {
  const points = [0.49, 3.2].map((value, i) => ({ card: i + 1, title: `Carte ${i + 1}`, value, side: "" as const, out: false, latest: false }));
  const type = { ...by_type[0]!, cost: { ...by_type[0]!.cost, kind: "" as const, high: null, points } };
  const shown = async () => {
    const { find } = await mount(StatsFacts, { stats: { ...stats, board: "flux", by_type: [type] } });
    const cell = find("[data-measure=cost]")!;
    return [cell.querySelector("[data-test=type-range]")!.textContent, cell.querySelector("[data-test=type-targets]")!.getAttribute("href"), [...cell.querySelectorAll("[data-test=type-bounds] span")].map((b) => b.textContent)];
  };
  assert.deepEqual(await shown(), ["pas de cible Cibles", "/instance/boards/flux#targets", ["min 0,49\u00a0$US", "max 3,20\u00a0$US"]]);
  await inLanguage("en", async () => assert.deepEqual(await shown(), ["no target Targets", "/instance/boards/flux#targets", ["min $0.49", "max $3.20"]]));
});
