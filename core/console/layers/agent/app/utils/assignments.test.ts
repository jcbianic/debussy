import { test } from "node:test";
import assert from "node:assert/strict";
import {
  AGENT_COMMANDS, LEARNING_AMONG, agentActs, agentFaceUrl, agentPath, agentProposalDecision, agentProposalMakes, agentTab, agentTabQuery, agentTabs,
  comparedOutcomes, comparedRows, emptyLearning, toLearningRequest,
} from "./assignments.ts";
import type { ComparedAgent, PostComparison } from "./assignments.ts";

test("an agent's page is at its id, its face beside it, both escaped", () => {
  assert.equal(agentPath("lead"), "/organisation/lead");
  assert.equal(agentFaceUrl("a b"), "/api/agents/a%20b/face");
});

test("its view is in the URL: its assignments by default, its instructions or its versions when asked", () => {
  assert.equal(agentTab({}), "assignments");
  assert.equal(agentTab({ view: "versions" }), "versions");
  assert.equal(agentTab({ view: "instructions" }), "instructions");
  assert.equal(agentTab({ view: "learning" }), "learning");
  assert.equal(agentTab({ view: "comparison" }), "comparison");
  assert.equal(agentTab({ view: "delegations" }), "delegations");
  assert.equal(agentTab({ view: "autre" }), "assignments");
  assert.deepEqual(agentTabQuery("assignments"), {});
  assert.deepEqual(agentTabQuery("versions"), { view: "versions" });
  assert.deepEqual(agentTabs(3, 2, 1, 4, 5).map((t) => [t.id, t.label]), [
    ["assignments", "Affectations · 3"], ["delegations", "Délégations · 5"], ["versions", "Versions · 2"], ["comparison", "Comparaison · 1"], ["instructions", "Instructions"],
    ["learning", "Apprentissage · 4"],
  ]);
});

test("a command per view, each showing it, and one that opens « Apprendre de ses affectations »", () => {
  assert.deepEqual(AGENT_COMMANDS.list.map((c) => [c.id, c.keys]), [
    ["agent.assignments", ["a"]], ["agent.delegations", ["d"]], ["agent.versions", ["v"]], ["agent.comparison", ["o"]], ["agent.instructions", ["i"]],
    ["agent.learning", ["p"]], ["agent.learn", ["l"]],
  ]);
  const shown: string[] = [];
  const acts = agentActs((t) => shown.push(t), () => shown.push("learn"));
  acts["agent.versions"]();
  acts["agent.comparison"]();
  acts["agent.instructions"]();
  acts["agent.assignments"]();
  acts["agent.learning"]();
  acts["agent.learn"]();
  acts["agent.delegations"]();
  assert.deepEqual(shown, ["versions", "comparison", "instructions", "assignments", "learning", "learn", "delegations"]);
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
