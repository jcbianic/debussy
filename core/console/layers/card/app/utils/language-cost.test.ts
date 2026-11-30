// What the card's cost and its targets say, in the reader's language: French is the reference (cards.test.ts), English is here.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { cardCostFamilyLabel, cardCostPartLabel, cardRailCost, cardRailTargets } from "./cardRail.ts";

const en = tongueOf("en");

test("the cost's parts, its models and its rail say themselves in English", () => {
  const cost = { total_usd: 10, parts: [{ part: "handler", agent: "o", count: 1, cost_usd: 6 }, { part: "sub-cards", agent: "", count: 2, cost_usd: 4 }],
    families: [{ family: "sonnet", cost_usd: 8, estimated: false }, { family: "other", cost_usd: 2, estimated: true }] } as unknown as Parameters<typeof cardRailCost>[0];
  assert.equal(cardCostPartLabel(cost.parts[1]!, en), "Sub-cards · ×2");
  assert.equal(cardCostFamilyLabel(cost.families[1]!, en), "Other (estimated)");
  assert.deepEqual(cardRailCost(cost, en).parts.map((p) => p.label), ["Handler", "Sub-cards"]);
});

test("the targets of a card say their measure and their gap in English", () => {
  const gaps = [{ measure: "cost", state: "", state_label: "", value: 3, target: 2, delta: 1, over: true }, { measure: "stay", state: "build", state_label: "Build", value: 60, target: 120, delta: -60, over: false }] as unknown as Parameters<typeof cardRailTargets>[0];
  const rows = cardRailTargets(gaps, en).rows;
  assert.deepEqual(rows.map((r) => [r.label, r.gap]), [["Cost", "+$1.00"], ["Stay · Build", "within target"]]);
});
