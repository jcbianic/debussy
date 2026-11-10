import { test } from "node:test";
import assert from "node:assert/strict";
import { AGENT_COMMANDS, agentActs, agentFaceUrl, agentPath, agentTab, agentTabQuery, agentTabs } from "./assignments.ts";

test("an agent's page is at its id, its face beside it, both escaped", () => {
  assert.equal(agentPath("lead"), "/organisation/lead");
  assert.equal(agentFaceUrl("a b"), "/api/agents/a%20b/face");
});

test("its view is in the URL: its assignments by default, its instructions or its versions when asked", () => {
  assert.equal(agentTab({}), "assignments");
  assert.equal(agentTab({ view: "versions" }), "versions");
  assert.equal(agentTab({ view: "instructions" }), "instructions");
  assert.equal(agentTab({ view: "autre" }), "assignments");
  assert.deepEqual(agentTabQuery("assignments"), {});
  assert.deepEqual(agentTabQuery("versions"), { view: "versions" });
  assert.equal(agentTab({ view: "delegations" }), "delegations");
  assert.deepEqual(agentTabs(3, 2, 1).map((t) => [t.id, t.label]), [
    ["assignments", "Affectations · 3"], ["delegations", "Délégations · 1"], ["versions", "Versions · 2"], ["instructions", "Instructions"],
  ]);
});

test("a command per view, each showing it", () => {
  assert.deepEqual(AGENT_COMMANDS.list.map((c) => [c.id, c.keys]), [["agent.assignments", ["a"]], ["agent.delegations", ["d"]], ["agent.versions", ["v"]], ["agent.instructions", ["i"]]]);
  const shown: string[] = [];
  const acts = agentActs((t) => shown.push(t));
  acts["agent.versions"]();
  acts["agent.instructions"]();
  acts["agent.assignments"]();
  acts["agent.delegations"]();
  assert.deepEqual(shown, ["versions", "instructions", "assignments", "delegations"]);
});
