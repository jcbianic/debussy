import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentCosts } from "../../utils/assignments.ts";
import CostDelegations from "./CostDelegations.vue";

const costs = (delegations: object[]) => ({
  own_usd: 2, delegated_usd: 12, delegations,
}) as unknown as AgentCosts;
const given = [
  { agent: "writer", agent_name: "Rédactrice", title: "Plume", description: "Écrit.", count: 1, cost_usd: 5, mean_usd: 5, share: 0.3571 },
  { agent: "reviewer", agent_name: "reviewer", count: 2, cost_usd: 4, mean_usd: 2, share: 0.2857 },
  { agent: "tester", agent_name: "tester", count: 1, cost_usd: 3, mean_usd: 3, share: 0.2143 },
];

test("an agent a row, with how many, the cost, the mean and the share, each opening the agent's page", async () => {
  const { findAll } = await mount(CostDelegations, { costs: costs(given) });
  const rows = findAll("[data-test=agent-delegated]");
  assert.deepEqual(rows.map((r) => r.querySelector("a")!.getAttribute("href")), ["/agents/writer", "/agents/reviewer", "/agents/tester"]);
  assert.match(rows[0]!.textContent!, /Rédactrice.*1.*5,00\u00a0\$US.*5,00\u00a0\$US.*36 %/);
  assert.match(rows[1]!.textContent!, /reviewer.*2.*4,00\u00a0\$US.*2,00\u00a0\$US.*29 %/);
});

test("393:C6 a delegated agent shows its title, and none when it has none (393:C8)", async () => {
  const { findAll } = await mount(CostDelegations, { costs: costs(given) });
  const rows = findAll("[data-test=agent-delegated]");
  assert.equal(rows[0]!.querySelector("[data-test=role]")!.textContent, "Plume");
  assert.equal(rows[1]!.querySelector("[data-test=role]"), null);
});

test("the own cost is told apart from the delegated one, and no delegation says so", async () => {
  const { find } = await mount(CostDelegations, { costs: costs(given) });
  assert.match(find(".tiles")!.textContent!, /Propre2,00\u00a0\$US[\s\S]*Délégué12,00\u00a0\$US/);
  const none = await mount(CostDelegations, { costs: costs([]) });
  assert.match(none.find("[data-test=agent-delegations]")!.textContent!, /Aucune délégation/);
  assert.equal(none.find("table"), null);
});
