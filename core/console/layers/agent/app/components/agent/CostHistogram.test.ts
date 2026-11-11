import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentCosts } from "../../utils/assignments.ts";
import CostHistogram from "./CostHistogram.vue";

const costs = {
  sessions: { count: 4, mean_usd: 2.25, median_usd: 1.5, p90_usd: 4.1, histogram: [{ low: 1, high: 3, count: 3 }, { low: 3, high: 5, count: 1 }] },
  series: [],
} as unknown as AgentCosts;

test("a bar per range of dollars, as tall as its sessions, between the least and the most a session cost", async () => {
  const { findAll } = await mount(CostHistogram, { costs });
  const bars = findAll("[data-test=bar]") as HTMLElement[];
  assert.deepEqual(bars.map((b) => b.getAttribute("title")), ["$1.00 à $3.00 : 3", "$3.00 à $5.00 : 1"]);
  assert.deepEqual(bars.map((b) => b.style.getPropertyValue("--sk-bar")), ["1", String(1 / 3)]);
  assert.deepEqual(findAll(".bars__axis span").map((s) => s.textContent), ["$1.00", "$5.00"]);
});
