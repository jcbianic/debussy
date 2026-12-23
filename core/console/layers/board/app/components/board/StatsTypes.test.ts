import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import StatsTypes from "./StatsTypes.vue";

const none = { median: null, low: null, high: null, n: 0, kind: "" as const, short: false, need: 8, count: 0, points: [] };
const by_type = [
  { type: "m", label: "Moyenne", cards: 2,
    cost: { median: 1.8, low: null, high: 2, n: 0, kind: "target" as const, short: false, need: 8, count: 2, points: [{ card: 3, title: "Carte 3", value: 1.5, side: "below" as const, out: false, latest: false }, { card: 4, title: "Carte 4", value: 2.1, side: "above" as const, out: true, latest: true }] },
    lead: { ...none, median: 7200, count: 1, points: [{ card: 3, title: "Carte 3", value: 7200, side: "" as const, out: false, latest: true }] } },
  { type: "s", label: "Petite", cards: 0, cost: none, lead: none },
];

test("a block per type in the brick's order, a cost cell then a lead cell, each with its median and its range", async () => {
  const { findAll } = await mount(StatsTypes, { types: by_type, board: "flux" });
  const rows = findAll("[data-test=board-stats-types] > li").map((li) => [li.querySelector("b")!.textContent, ...[...li.querySelectorAll("[data-test=type-spread]")].map((c) => c.querySelector("[data-test=type-median]")!.textContent + " " + c.querySelector("[data-test=type-range]")!.textContent)]);
  assert.deepEqual(rows, [["Moyenne", "1,80\u00a0$US cible ≤ 2,00\u00a0$US", "2 h pas de cible Cibles"], ["Petite", "— pas de cible Cibles", "— pas de cible Cibles"]]);
});

test("the point the brick marks is the diamond, and nothing is marked `data-miss`", async () => {
  const { findAll, find } = await mount(StatsTypes, { types: by_type, board: "flux" });
  assert.deepEqual(findAll("[data-test=board-stats-types] a[data-flag]").map((a) => a.getAttribute("title")), ["Carte 4 · 2,10\u00a0$US"]);
  assert.equal(find("[data-miss]"), null);
});

test("a type with no finished card says so in each cell", async () => {
  const { findAll } = await mount(StatsTypes, { types: [by_type[1]], board: "flux" });
  assert.deepEqual(findAll("[data-test=type-none]").map((p) => p.textContent), ["Aucune carte terminée", "Aucune carte terminée"]);
});

test("a board with no type draws nothing", async () => {
  assert.equal((await mount(StatsTypes, { types: [], board: "flux" })).find("[data-test=board-stats-types]"), null);
});
