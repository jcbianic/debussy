import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import StatsTypes from "./StatsTypes.vue";

const by_type = [
  { type: "m", label: "Moyenne", cards: 3, cost_median_usd: 1.8, cost_target_usd: 2, lead_median_s: 7200, lead_target_s: 3600 },
  { type: "s", label: "Petite", cards: 0, cost_median_usd: null, cost_target_usd: 1, lead_median_s: null, lead_target_s: null },
];

test("a block per type, each median beside its target, the one over its target marked", async () => {
  const { findAll } = await mount(StatsTypes, { types: by_type });
  const rows = findAll("[data-test=board-stats-types] > li").map((li) => [li.querySelector("b")!.textContent, ...[...li.querySelectorAll(".board-types__row")].map((r) => r.textContent!.replace(/\s+/g, " ").trim())]);
  assert.deepEqual(rows, [["Moyenne", "Coût$1.80 / $2.00", "Délai2 h 00 / 1 h 00"], ["Petite", "Coût—", "Délai—"]]);
  assert.deepEqual(findAll("[data-miss]").map((c) => c.textContent), ["2 h 00 / 1 h 00"]);
});

test("no type with a target draws nothing", async () => {
  assert.equal((await mount(StatsTypes, { types: [] })).find("[data-test=board-stats-types]"), null);
});
