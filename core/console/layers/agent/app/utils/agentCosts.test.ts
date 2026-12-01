import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { agentCostChart, agentCostFigures } from "./agentCosts.ts";
import type { AgentCosts } from "./assignments.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");

const point = (session: string, at: string, cost_usd: number) => ({ session, at, cost_usd });
const costs = (over: Partial<Record<string, unknown>> = {}) => ({
  agent: "lead", version: null, since: "2026-11-06", until: "2026-11-12",
  sessions: { count: 3, mean_usd: 2, median_usd: 1.5, p90_usd: 3, histogram: [] },
  points: [point("s-1", "2026-11-08T10:02:00Z", 0.5), point("s-2", "2026-11-09T14:02:00Z", 1.5), point("s-3", "2026-11-11T09:30:00Z", 4)],
  own_usd: 6, delegated_usd: 4, delegations: [], series: [],
  ...over,
}) as unknown as AgentCosts;

test("the three figures are the total with its sessions, the median per session and the share of the delegations", () => {
  const [total, median, share] = agentCostFigures(costs(), fr);
  assert.deepEqual([total!.value, total!.label], ["$10.00", "3 session(s)"]);
  assert.deepEqual([median!.value, median!.label], ["$1.50", "médiane par session"]);
  assert.deepEqual([share!.value, share!.label], ["40 %", "en délégations"]);
  assert.deepEqual(agentCostFigures(costs(), en).map((f) => f.label), ["3 session(s)", "median per session", "in delegations"]);
});

test("a cost that is all delegated reads 100 %, and none at all reads 0 %, never NaN", () => {
  assert.equal(agentCostFigures(costs({ own_usd: 0, delegated_usd: 5 }), fr)[2]!.value, "100 %");
  assert.equal(agentCostFigures(costs({ own_usd: 0, delegated_usd: 0 }), fr)[2]!.value, "0 %");
});

test("the chart has a point per session, oldest first, each with its session as id and its date and exact cost as label, in both languages", () => {
  const c = agentCostChart(costs(), fr, "UTC")!;
  const [piece] = c.series[0]!.pieces;
  assert.deepEqual(piece!.map((p) => [p.id, p.v]), [["s-1", 0.5], ["s-2", 1.5], ["s-3", 4]]);
  assert.deepEqual(piece!.map((p) => p.label), ["8 nov., 10:02 · $0.50", "9 nov., 14:02 · $1.50", "11 nov., 09:30 · $4.00"]);
  assert.equal(piece![0]!.t, Date.parse("2026-11-08T10:02:00Z"));
  assert.equal(agentCostChart(costs(), en, "UTC")!.series[0]!.pieces[0]![0]!.label, "Nov 8, 10:02 · $0.50");
  assert.equal(c.band, undefined);
});

test("the chart spans the window, and an open window starts at the first session", () => {
  const c = agentCostChart(costs(), fr, "UTC")!;
  assert.deepEqual([c.start, c.end], ["2026-11-06T00:00:00Z", "2026-11-12T23:59:59Z"]);
  assert.equal(agentCostChart(costs({ since: "" }), fr, "UTC")!.start, "2026-11-08T10:02:00Z");
});

test("the scale never goes under 0, a cost never being negative, and every point lies inside it", () => {
  const c = agentCostChart(costs({ points: [point("a", "2026-11-08T10:00:00Z", 0), point("b", "2026-11-09T10:00:00Z", 2)] }), fr, "UTC")!;
  assert.equal(c.min, 0);
  assert.ok(c.max >= 2);
  assert.ok(c.grid[0] === 0 && c.grid.every((g) => g >= 0));
});

test("each session is also a row of the table for a screen reader, with its date and its cost", () => {
  const c = agentCostChart(costs(), fr, "UTC")!;
  assert.deepEqual(c.rows[1], { key: "s-2", when: "9 nov., 14:02", cost: "$1.50" });
  assert.equal(c.rows.length, 3);
});

test("with no session there is no chart", () => {
  assert.equal(agentCostChart(costs({ points: [] }), fr, "UTC"), null);
});
