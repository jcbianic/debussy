import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardCost } from "../../utils/cards.ts";
import CostSplit from "./CostSplit.vue";

const cost = (o: Partial<CardCost> = {}): CardCost => ({
  card: 1, total_usd: 8,
  parts: [
    { part: "orchestrator", agent: "card-orchestrator", count: 1, cost_usd: 4 },
    { part: "delegation", agent: "reviewer", count: 2, cost_usd: 3 },
    { part: "delegation", agent: "tester", count: 1, cost_usd: 1 },
  ],
  models: [], families: [{ family: "opus", cost_usd: 6, estimated: false }, { family: "sonnet", cost_usd: 2, estimated: true }],
  phases: [{ state: "framing", label: "Cadrage", cost_usd: 5 }, { state: "build", label: "", cost_usd: 3 }],
  ...o,
}) as CardCost;

test("three splits, each a bar a line as tall as its cost, adding up to the total", async () => {
  const { find, findAll } = await mount(CostSplit, { cost: cost() });
  assert.equal(find("[data-test=card-cost-total]")!.textContent, "$8.00");
  for (const key of ["parts", "models", "phases"]) {
    const sum = findAll(`[data-test=card-cost-${key}] [data-test=card-cost-row] b`).reduce((n, b) => n + Number(b.textContent!.slice(1)), 0);
    assert.equal(sum, 8, key);
  }
  const bars = findAll("[data-test=card-cost-parts] [data-test=bar]").map((b) => (b as HTMLElement).style.getPropertyValue("--sk-bar"));
  assert.deepEqual(bars, ["1", "0.75", "0.25"]);
});

test("a delegation to each agent delegated to has its own line, the families are named, an estimate is marked", async () => {
  const { findAll } = await mount(CostSplit, { cost: cost() });
  const rows = (key: string) => findAll(`[data-test=card-cost-${key}] [data-test=card-cost-row]`).map((r) => r.textContent);
  assert.deepEqual(rows("parts"), ["Orchestrateur · card-orchestrator$4.00", "Délégation · reviewer · ×2$3.00", "Délégation · tester$1.00"]);
  assert.deepEqual(rows("models"), ["Opus$6.00", "Sonnet (estimé)$2.00"]);
  assert.deepEqual(rows("phases"), ["Cadrage$5.00", "Avant le premier état$3.00"]);
});

test("a card that cost nothing says so", async () => {
  const { find } = await mount(CostSplit, { cost: cost({ total_usd: 0, parts: [], families: [], phases: [] }) });
  assert.match(find("[data-test=card-cost]")!.textContent!, /Aucun run/);
  assert.equal(find("[data-test=card-cost-parts]"), null);
});
