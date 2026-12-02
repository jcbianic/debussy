// What the card's cost and its targets say, in the reader's language: French is the reference (cards.test.ts), English is here.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { cardCostFamilyLabel, cardCostPartLabel, cardRailCost } from "./cardRail.ts";

const en = tongueOf("en");

test("the cost's parts, its models and its rail say themselves in English", () => {
  const cost = { total_usd: 10, parts: [{ part: "handler", agent: "o", count: 1, cost_usd: 6 }, { part: "sub-cards", agent: "", count: 2, cost_usd: 4 }],
    families: [{ family: "sonnet", cost_usd: 8, estimated: false }, { family: "other", cost_usd: 2, estimated: true }] } as unknown as Parameters<typeof cardRailCost>[0];
  assert.equal(cardCostPartLabel(cost.parts[1]!, en), "Sub-cards · ×2");
  assert.equal(cardCostFamilyLabel(cost.families[1]!, en), "Other (estimated)");
  assert.deepEqual(cardRailCost(cost, en).parts.map((p) => p.label), ["Handler", "Sub-cards"]);
});
