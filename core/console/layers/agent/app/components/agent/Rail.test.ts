import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentPost, AgentView } from "../../utils/assignments.ts";
import Rail from "./Rail.vue";

const agent = (o: Partial<AgentView>): AgentView =>
  ({
    id: "lead", declared_by: ["core", "instance"], name: "Ravel", face: "imagery/ravel.png", personality: "Précis, sobre.", instructions: "",
    model: "opus", effort: "high", skills: ["tdd", "pr"], allowed_tools: [], disallowed_tools: ["WebFetch"], error: "", assignments: 2, cost_usd: 0.5,
    department: "", shown: "Ravel", ...o,
  }) as AgentView;

test("its persona shows its face, its name and its personality; its permissions, who declares it, its model, its skills and its tools", async () => {
  const { find } = await mount(Rail, { agent: agent({}), face: "/api/agents/lead/face", posts: [] });
  assert.equal(find("[data-test=agent-face]")!.getAttribute("src"), "/api/agents/lead/face");
  assert.match(find("[data-test=agent-persona]")!.textContent!, /Ravel[\s\S]*Précis, sobre\./);
  const facts = find("[data-test=agent-permissions]")!.textContent!;
  assert.match(facts, /le core \+ l'instance[\s\S]*opus[\s\S]*high[\s\S]*tdd, pr[\s\S]*tous[\s\S]*WebFetch/);
});

test("an agent without a persona or a face says so, and its tools when it restricts them", async () => {
  const { find } = await mount(Rail, { agent: agent({ name: "", shown: "lead", face: "", personality: "", declared_by: [], allowed_tools: ["Read"], disallowed_tools: [] }), face: null, posts: [] });
  assert.equal(find("[data-test=agent-face]"), null);
  assert.match(find("[data-test=agent-persona]")!.textContent!, /Aucun persona/);
  assert.match(find("[data-test=agent-permissions]")!.textContent!, /personne[\s\S]*Read[\s\S]*aucun/);
});

test("the posts it holds, each where it is, with its weight and its share; without a post, none", async () => {
  const post: AgentPost = { agent: "lead", on_duty: false, scope: "ticket:7", scope_name: "Le ticket 7", post: "Handler des tickets", function: "handler", weight: 3, share: 75, requests: "" };
  const { find } = await mount(Rail, { agent: agent({}), face: null, posts: [post] });
  assert.match(find("[data-test=agent-posts]")!.textContent!, /Handler des tickets[\s\S]*Le ticket 7 · poids 3 · 75 %/);
  assert.doesNotMatch(find("[data-test=agent-posts]")!.textContent!, /handler/);   // the word is not written, the label is
  const idle = await mount(Rail, { agent: agent({}), face: null, posts: [] });
  assert.match(idle.find("[data-test=agent-posts]")!.textContent!, /Aucun poste : il ne reçoit que des délégations/);
});

test("its department sits with its persona and leads to the departments; without one, nothing is said", async () => {
  const { find } = await mount(Rail, { agent: agent({ department: "Tech" }), face: null, posts: [] });
  assert.match(find("[data-test=agent-persona] [data-test=agent-department]")!.textContent!, /Département · Tech/);
  assert.equal(find("[data-test=agent-department] a")!.getAttribute("href"), "/organisation?view=departments");
  assert.equal(find("[data-test=agent-line]"), null);
  const none = await mount(Rail, { agent: agent({}), face: null, posts: [] });
  assert.equal(none.find("[data-test=agent-department]"), null);
});

test("a post that holds requests leads to them", async () => {
  const post: AgentPost = { agent: "lead", on_duty: false, scope: "flux:1", scope_name: "Flux", post: "Steward", function: "steward", weight: 1, share: 100, requests: "poste-master-flux" };
  const { find, findAll } = await mount(Rail, { agent: agent({}), face: null, posts: [post, { ...post, post: "Task Steward", requests: "" }] });
  assert.deepEqual(findAll("[data-test=agent-post-requests]").map((a) => a.getAttribute("href")!.endsWith("/poste-master-flux")), [true]);
  assert.match(find("[data-test=agent-post-requests]")!.textContent!, /Requêtes · Steward, Flux/);
});

test("its rail gives its id to copy, exactly", async () => {
  const { find, emitted } = await mount(Rail, { agent: agent({ id: "k7m2qx" }), face: null, posts: [] });
  (find("[data-test=agent-id] [data-test=copy-id]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.copy, [["k7m2qx"]]);
});

test("an agent that has a short title shows it in its persona; without one, nothing is made up", async () => {
  const { find } = await mount(Rail, { agent: agent({ title: "Designer UX/UI" }), face: null, posts: [] });
  assert.equal(find("[data-test=agent-title]")!.textContent!.trim(), "Designer UX/UI");
  const bare = await mount(Rail, { agent: agent({ title: "" }), face: null, posts: [] });
  assert.equal(bare.find("[data-test=agent-title]"), null);
});
