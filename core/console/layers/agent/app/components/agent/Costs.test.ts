import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentCosts } from "../../utils/assignments.ts";
import Costs from "./Costs.vue";

const costs = (count: number) => ({
  agent: "lead", version: null, since: "2026-11-01", until: "2026-11-12",
  sessions: { count, mean_usd: 2.25, median_usd: 1.5, p90_usd: 4.1, histogram: count ? [{ low: 1, high: 5, count }] : [] },
  own_usd: 9, delegated_usd: 0, delegations: [],
  runs: { resolved: 0, mean: 0, median: 0, histogram: [], unresolved: 0, under_way: 0 },
  series: count ? [{ day: "2026-11-09", sessions: count, cost_usd: 9 }] : [],
}) as unknown as AgentCosts;

test("its figures are the brick's, with the histogram and the series under them", async () => {
  const { find } = await mount(Costs, { costs: costs(4) });
  assert.match(find(".tiles")!.textContent!, /Sessions4[\s\S]*Coût moyen\$2\.25[\s\S]*Médiane\$1\.50[\s\S]*p90\$4\.10/);
  assert.ok(find("[data-test=agent-cost-histogram]") && find("[data-test=agent-cost-series]") && find("[data-test=agent-delegations]") && find("[data-test=agent-runs]"));
});

test("a window with no session says so and draws no chart", async () => {
  const { find } = await mount(Costs, { costs: costs(0) });
  assert.match(find("[data-test=agent-costs]")!.textContent!, /Aucune session/);
  assert.equal(find(".bars"), null);
});
