import { test } from "node:test";
import assert from "node:assert/strict";
import {
  AGENT_COMMANDS, LEARNING_AMONG, agentActs, agentFaceUrl, agentPath, agentProposalDecision, agentProposalMakes, agentTab, agentTabQuery, agentTabs,
  emptyLearning, toLearningRequest,
} from "./assignments.ts";

test("an agent's page is at its id, its face beside it, both escaped", () => {
  assert.equal(agentPath("lead"), "/organisation/lead");
  assert.equal(agentFaceUrl("a b"), "/api/agents/a%20b/face");
});

test("its view is in the URL: its assignments by default, its instructions or its versions when asked", () => {
  assert.equal(agentTab({}), "assignments");
  assert.equal(agentTab({ view: "versions" }), "versions");
  assert.equal(agentTab({ view: "instructions" }), "instructions");
  assert.equal(agentTab({ view: "learning" }), "learning");
  assert.equal(agentTab({ view: "autre" }), "assignments");
  assert.deepEqual(agentTabQuery("assignments"), {});
  assert.deepEqual(agentTabQuery("versions"), { view: "versions" });
  assert.deepEqual(agentTabs(3, 2, 1).map((t) => [t.id, t.label]), [
    ["assignments", "Affectations · 3"], ["versions", "Versions · 2"], ["instructions", "Instructions"], ["learning", "Apprentissage · 1"],
  ]);
});

test("a command per view, each showing it, and one that opens « Apprendre de ses affectations »", () => {
  assert.deepEqual(AGENT_COMMANDS.list.map((c) => [c.id, c.keys]), [
    ["agent.assignments", ["a"]], ["agent.versions", ["v"]], ["agent.instructions", ["i"]], ["agent.learning", ["p"]], ["agent.learn", ["l"]],
  ]);
  const shown: string[] = [];
  const acts = agentActs((t) => shown.push(t), () => shown.push("learn"));
  acts["agent.versions"]();
  acts["agent.instructions"]();
  acts["agent.assignments"]();
  acts["agent.learning"]();
  acts["agent.learn"]();
  assert.deepEqual(shown, ["versions", "instructions", "assignments", "learning", "learn"]);
});

test("a learning reads the assignments of its version now by default, and is sent the count only for the last ones", () => {
  assert.deepEqual(emptyLearning(), { among: "version", last: 5 });
  assert.deepEqual(toLearningRequest({ among: "last", last: 3 }), { among: "last", last: 3 });
  assert.deepEqual(toLearningRequest({ among: "all", last: 3 }), { among: "all" });
  assert.deepEqual(LEARNING_AMONG.map((a) => a.id), ["version", "last", "all"]);
});

test("a proposal says whether it makes a new version and what it changes, and the Director's decision", () => {
  assert.equal(agentProposalMakes({ version: true, changes: ["instructions", "disallowed_tools"] }), "Nouvelle version : instructions, outils interdits");
  assert.match(agentProposalMakes({ version: false, changes: [] }), /^Même version/);
  assert.deepEqual(agentProposalDecision(""), { label: "en attente du Directeur", tone: "warn" });
  assert.deepEqual(agentProposalDecision("accepted"), { label: "acceptée", tone: "ok" });
  assert.deepEqual(agentProposalDecision("refused"), { label: "refusée", tone: "neutral" });
});
