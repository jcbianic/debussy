import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentCosts } from "../../utils/assignments.ts";
import CostSeries from "./CostSeries.vue";

const costs = {
  sessions: { count: 3, mean_usd: 2, median_usd: 2, p90_usd: 3, histogram: [] },
  series: [{ day: "2026-11-09", sessions: 1, cost_usd: 1 }, { day: "2026-11-10", sessions: 0, cost_usd: 0 }, { day: "2026-11-11", sessions: 2, cost_usd: 5 }],
} as unknown as AgentCosts;

test("a bar a day, empty days included, from the first day to the last, each saying its dollars and sessions", async () => {
  const { findAll } = await mount(CostSeries, { costs });
  const bars = findAll("[data-test=bar]") as HTMLElement[];
  assert.deepEqual(bars.map((b) => b.getAttribute("title")), ["2026-11-09 : $1.00 · 1 session(s)", "2026-11-10 : $0.00 · 0 session(s)", "2026-11-11 : $5.00 · 2 session(s)"]);
  assert.deepEqual(bars.map((b) => b.style.getPropertyValue("--sk-bar")), ["0.2", "0", "1"]);
  assert.deepEqual(findAll(".bars__axis span").map((s) => s.textContent), ["2026-11-09", "2026-11-11"]);
});
