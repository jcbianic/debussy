import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentPost, AgentView } from "../../utils/assignments.ts";
import Rail from "./Rail.vue";

const agent = (o: Partial<AgentView>): AgentView =>
  ({
    id: "lead", declared_by: ["core", "instance"], name: "Ravel", face: "imagery/ravel.png", personality: "Précis, sobre.", instructions: "",
    model: "opus", effort: "high", skills: ["tdd", "pr"], allowed_tools: [], disallowed_tools: ["WebFetch"], function: "orchestrator", error: "", assignments: 2, cost_usd: 0.5, ...o,
  }) as AgentView;

test("its persona shows its face, its name and its personality; its permissions, who declares it, its model, its skills and its tools", async () => {
  const { find } = await mount(Rail, { agent: agent({}), face: "/api/agents/lead/face", posts: [] });
  assert.equal(find("[data-test=agent-face]")!.getAttribute("src"), "/api/agents/lead/face");
  assert.match(find("[data-test=agent-persona]")!.textContent!, /Ravel[\s\S]*Précis, sobre\./);
  const facts = find("[data-test=agent-permissions]")!.textContent!;
  assert.match(facts, /le core \+ l'instance[\s\S]*opus[\s\S]*high[\s\S]*tdd, pr[\s\S]*tous[\s\S]*WebFetch/);
});

test("an agent without a persona or a face says so, and its tools when it restricts them", async () => {
  const { find } = await mount(Rail, { agent: agent({ name: "", face: "", personality: "", declared_by: [], allowed_tools: ["Read"], disallowed_tools: [] }), face: null, posts: [] });
  assert.equal(find("[data-test=agent-face]"), null);
  assert.match(find("[data-test=agent-persona]")!.textContent!, /Aucun persona/);
  assert.match(find("[data-test=agent-permissions]")!.textContent!, /personne[\s\S]*Read[\s\S]*aucun/);
});

test("its function and the posts it holds, each where it is, with its weight and its share; without a function, none", async () => {
  const post: AgentPost = { scope: "ticket:7", scope_name: "Le ticket 7", post: "Orchestrateur des tickets", function: "orchestrator", weight: 3, share: 75 };
  const { find } = await mount(Rail, { agent: agent({}), face: null, posts: [post] });
  assert.match(find("[data-test=agent-posts]")!.textContent!, /orchestrator[\s\S]*Orchestrateur des tickets[\s\S]*Le ticket 7 · poids 3 · 75 %/);
  const alone = await mount(Rail, { agent: agent({ function: "" }), face: null, posts: [] });
  assert.match(alone.find("[data-test=agent-posts]")!.textContent!, /Aucune fonction/);
  const idle = await mount(Rail, { agent: agent({}), face: null, posts: [] });
  assert.match(idle.find("[data-test=agent-posts]")!.textContent!, /Aucun poste ne le prend encore/);
});
