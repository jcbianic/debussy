import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentCosts } from "../../utils/assignments.ts";
import RunsToSolve from "./RunsToSolve.vue";

const costs = (runs: object) => ({ runs }) as unknown as AgentCosts;
const solved = {
  resolved: 4, mean: 2.25, median: 1.5, unresolved: 1, under_way: 2,
  histogram: [{ runs: 1, count: 2 }, { runs: 2, count: 1 }, { runs: 3, count: 0 }, { runs: 4, count: 0 }, { runs: 5, count: 1 }],
};

test("its figures are the brick's, the unresolved and the work under way told apart", async () => {
  const { find } = await mount(RunsToSolve, { costs: costs(solved) });
  assert.match(find(".tiles")!.textContent!, /Résolues4[\s\S]*Runs en moyenne2\.25[\s\S]*Médiane1\.5[\s\S]*Non résolues1[\s\S]*En cours2/);
});

test("a bar for each number of runs, from the least to the most", async () => {
  const { findAll, find } = await mount(RunsToSolve, { costs: costs(solved) });
  assert.deepEqual(findAll("[data-test=bar]").map((b) => b.getAttribute("title")), [
    "1 run(s) : 2", "2 run(s) : 1", "3 run(s) : 0", "4 run(s) : 0", "5 run(s) : 1",
  ]);
  assert.match(find(".bars__axis")!.textContent!, /1 run\(s\).*5 run\(s\)/);
});

test("no assignment resolved says so and draws no chart", async () => {
  const none = { resolved: 0, mean: 0, median: 0, unresolved: 0, under_way: 3, histogram: [] };
  const { find } = await mount(RunsToSolve, { costs: costs(none) });
  assert.match(find("[data-test=agent-runs]")!.textContent!, /Aucune affectation n'est résolue/);
  assert.equal(find(".bars"), null);
});
