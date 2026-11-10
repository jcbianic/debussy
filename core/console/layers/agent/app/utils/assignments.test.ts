import { test } from "node:test";
import assert from "node:assert/strict";
import { AGENT_COMMANDS, agentActs, agentFaceUrl, agentPath, agentTab, agentTabQuery, agentTabs, comparedOutcomes, comparedRows } from "./assignments.ts";
import type { ComparedAgent, PostComparison } from "./assignments.ts";

test("an agent's page is at its id, its face beside it, both escaped", () => {
  assert.equal(agentPath("lead"), "/organisation/lead");
  assert.equal(agentFaceUrl("a b"), "/api/agents/a%20b/face");
});

test("its view is in the URL: its assignments by default, its instructions or its versions when asked", () => {
  assert.equal(agentTab({}), "assignments");
  assert.equal(agentTab({ view: "versions" }), "versions");
  assert.equal(agentTab({ view: "instructions" }), "instructions");
  assert.equal(agentTab({ view: "comparison" }), "comparison");
  assert.equal(agentTab({ view: "delegations" }), "delegations");
  assert.equal(agentTab({ view: "autre" }), "assignments");
  assert.deepEqual(agentTabQuery("assignments"), {});
  assert.deepEqual(agentTabQuery("versions"), { view: "versions" });
  assert.deepEqual(agentTabs(3, 2, 1, 4).map((t) => [t.id, t.label]), [
    ["assignments", "Affectations · 3"], ["delegations", "Délégations · 4"], ["versions", "Versions · 2"], ["comparison", "Comparaison · 1"],
    ["instructions", "Instructions"],
  ]);
});

test("a command per view, each showing it", () => {
  assert.deepEqual(AGENT_COMMANDS.list.map((c) => [c.id, c.keys]), [
    ["agent.assignments", ["a"]], ["agent.delegations", ["d"]], ["agent.versions", ["v"]], ["agent.comparison", ["o"]], ["agent.instructions", ["i"]],
  ]);
  const shown: string[] = [];
  const acts = agentActs((t) => shown.push(t));
  acts["agent.versions"]();
  acts["agent.comparison"]();
  acts["agent.instructions"]();
  acts["agent.assignments"]();
  acts["agent.delegations"]();
  assert.deepEqual(shown, ["versions", "comparison", "instructions", "assignments", "delegations"]);
});

const tally = { assignments: 2, finished: 1, outcomes: { success: 1 }, cost_usd: 1.5, work_s: 600, interventions: 1 };
const compared = (o: Partial<ComparedAgent>): ComparedAgent => ({ agent: "satie", name: "", weight: 1, share: 50, versions: [], ...tally, ...o });

test("a post's comparison is a row per agent, by its name, then one per version under it, newest first", () => {
  const post: PostComparison = {
    scope: "desk:1", scope_name: "Le guichet", post: "Chef du guichet", function: "orchestrator",
    agents: [compared({ name: "Satie", versions: [{ number: 2, ...tally }, { number: 1, ...tally, finished: 0 }] }), compared({ agent: "poulenc" })],
  };
  assert.deepEqual(comparedRows(post).map((r) => [r.key, r.label, r.version, r.share, r.finished]), [
    ["satie", "Satie", 0, 50, 1], ["satie-v2", "v2", 2, 50, 1], ["satie-v1", "v1", 1, 50, 0], ["poulenc", "poulenc", 0, 50, 1],
  ]);
});

test("the outcomes are said in words, an unknown one as it is", () => {
  assert.equal(comparedOutcomes({ success: 2, failure: 1 }), "2 réussies · 1 échouée");
  assert.equal(comparedOutcomes({ abandon: 1 }), "1 abandon");
  assert.equal(comparedOutcomes({}), "—");
});
