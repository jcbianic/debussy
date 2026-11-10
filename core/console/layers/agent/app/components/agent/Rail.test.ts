import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentView } from "../../utils/assignments.ts";
import Rail from "./Rail.vue";

const agent = (o: Partial<AgentView>): AgentView =>
  ({
    id: "lead", declared_by: ["core", "instance"], name: "Ravel", face: "imagery/ravel.png", personality: "Précis, sobre.", instructions: "",
    model: "opus", effort: "high", skills: ["tdd", "pr"], allowed_tools: [], disallowed_tools: ["WebFetch"], error: "", assignments: 2, cost_usd: 0.5, ...o,
  }) as AgentView;

test("its persona shows its face, its name and its personality; its permissions, who declares it, its model, its skills and its tools", async () => {
  const { find } = await mount(Rail, { agent: agent({}), face: "/api/agents/lead/face" });
  assert.equal(find("[data-test=agent-face]")!.getAttribute("src"), "/api/agents/lead/face");
  assert.match(find("[data-test=agent-persona]")!.textContent!, /Ravel[\s\S]*Précis, sobre\./);
  const facts = find("[data-test=agent-permissions]")!.textContent!;
  assert.match(facts, /le core \+ l'instance[\s\S]*opus[\s\S]*high[\s\S]*tdd, pr[\s\S]*tous[\s\S]*WebFetch/);
});

test("an agent without a persona or a face says so, and its tools when it restricts them", async () => {
  const { find } = await mount(Rail, { agent: agent({ name: "", face: "", personality: "", declared_by: [], allowed_tools: ["Read"], disallowed_tools: [] }), face: null });
  assert.equal(find("[data-test=agent-face]"), null);
  assert.match(find("[data-test=agent-persona]")!.textContent!, /Aucun persona/);
  assert.match(find("[data-test=agent-permissions]")!.textContent!, /personne[\s\S]*Read[\s\S]*aucun/);
});
