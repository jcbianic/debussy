import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentListing } from "../../utils/assignments.ts";
import SkillHolders from "./SkillHolders.vue";

const listing = { agents: ["a", "b", "c", "d", "e"].map((id) => ({ id, name: `Agent ${id}`, shown: `Agent ${id}`, title: id === "a" ? "Titre a" : "", description: "", department: `Dept ${id}`, face: id === "a" ? "a.png" : "" })) } as unknown as AgentListing;

test("five agents give three faces and +2, and a trigger named for them", async () => {
  const { find, findAll } = await mount(SkillHolders, { ids: ["a", "b", "c", "d", "e"], listing, skill: "tdd" });
  assert.equal(findAll("[data-test=holders-trigger] .persona__face").length, 3);
  assert.match(find("[data-test=holders-more]")!.textContent!, /\+2/);
  assert.match(find("[data-test=holders-trigger]")!.getAttribute("aria-label")!, /installé sur 5 agents/);
  assert.equal(find("[data-test=holders-trigger] .persona__initial") === null, false);   // an agent without an image shows its initial
});

test("fewer than four agents show no +N; the list names each agent, its department, and leads to its Skills tab", async () => {
  const { find, findAll } = await mount(SkillHolders, { ids: ["b", "a"], listing, skill: "tdd" });
  assert.equal(find("[data-test=holders-more]"), null);
  const links = findAll("[data-test=holders-agent]");
  assert.deepEqual(links.map((l) => l.getAttribute("href")), ["/agents/a?view=skills", "/agents/b?view=skills"]);
  assert.match(links[0]!.textContent!, /Agent a[\s\S]*Titre a/);
  assert.doesNotMatch(links[0]!.textContent!, /Dept/);   // 393:C6: the title takes the department's place
  assert.ok(links[0]!.querySelector("[data-test=role]"));
  assert.equal(links[1]!.querySelector("[data-test=role]"), null);   // 393:C8
});

test("an id with no known agent is in mono, with no link; so is every id while the agents are not read", async () => {
  const { find, findAll } = await mount(SkillHolders, { ids: ["a", "ghost"], listing, skill: "tdd" });
  assert.equal(findAll("[data-test=holders-agent]").length, 1);
  assert.equal(find("[data-test=holders-unknown]")!.textContent!.trim(), "ghost");
  const wait = await mount(SkillHolders, { ids: ["a"], listing: null, skill: "tdd" });
  assert.equal(wait.findAll("[data-test=holders-agent]").length, 0);
  assert.equal(wait.find("[data-test=holders-unknown]")!.textContent!.trim(), "a");
});

test("Gérer leads to the skill's page", async () => {
  const { find } = await mount(SkillHolders, { ids: ["a"], listing, skill: "tdd" });
  assert.equal(find("[data-test=holders-manage]")!.getAttribute("href"), "/library/skills/tdd");
});

test("no agent says so, quietly, with no trigger", async () => {
  const { find } = await mount(SkillHolders, { ids: [], listing, skill: "tdd" });
  assert.match(find("[data-test=holders-none]")!.textContent!, /aucun agent/);
  assert.equal(find("[data-test=holders-trigger]"), null);
});

test("for a connector (tab connectors) the links lead to the Connectors tab, the words are the connector's, and there is no Gérer", async () => {
  const { find, findAll } = await mount(SkillHolders, { ids: ["b", "a"], listing, tab: "connectors" });
  assert.deepEqual(findAll("[data-test=holders-agent]").map((l) => l.getAttribute("href")), ["/agents/a?view=connectors", "/agents/b?view=connectors"]);
  assert.match(find("[data-test=holders-trigger]")!.getAttribute("aria-label")!, /2 agents/);
  assert.equal(find("[data-test=holders-manage]"), null);
  assert.match((await mount(SkillHolders, { ids: [], listing, tab: "connectors" })).find("[data-test=holders-none]")!.textContent!, /^\s*aucun\s*$/);
});
