import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardCost } from "../../utils/cards.ts";
import RailCost from "./RailCost.vue";

const cost = {
  card: 1, total_usd: 10,
  parts: [{ part: "orchestrator", agent: "o", count: 1, cost_usd: 6 }, { part: "delegation", agent: "a", count: 2, cost_usd: 4 }],
  models: [], families: [{ family: "sonnet", cost_usd: 8, estimated: false }, { family: "opus", cost_usd: 2, estimated: false }], phases: [],
} as unknown as CardCost;

test("the total, a bar as wide as each part's cost, the models in a line", async () => {
  const { find, findAll } = await mount(RailCost, { cost });
  assert.equal(find("[data-test=rail-cost-total]")!.textContent, "$10.00");
  assert.match(find("[data-test=rail-cost]")!.textContent!, /Sonnet 80 % · Opus 20 %/);
  assert.deepEqual(findAll("[data-test=rail-cost-part]").map((p) => [p.getAttribute("data-part"), (p as HTMLElement).style.flexGrow]), [["orchestrator", "60"], ["delegation", "40"]]);
  assert.match(find(".rail-legend")!.textContent!, /Orchestrateur\s*\$6\.00/);
});

test("the detail is the timeline's tab; with nothing spent, it says so, whether or not the cost is read", async () => {
  const { find, set, emitted } = await mount(RailCost, { cost });
  (find("[data-test=rail-cost-open]") as HTMLButtonElement).click();
  assert.equal(emitted.open!.length, 1);
  await set({ cost: { ...cost, total_usd: 0, parts: [], families: [] } });
  assert.ok(find("[data-test=rail-no-cost]"));
  await set({ cost: null });
  assert.ok(find("[data-test=rail-no-cost]"));
});
