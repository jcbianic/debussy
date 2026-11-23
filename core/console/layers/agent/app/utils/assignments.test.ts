import { test } from "node:test";
import assert from "node:assert/strict";
import {
  agentPlace,
  AGENT_COMMANDS, LEARNING_AMONG, agentActs, agentPath, organisationPath, agentProposalDecision, agentProposalMakes, agentTab, agentTabQuery, agentTabs, costBars, costDays, costWindow, costWindowQuery,
  comparedOutcomes, comparedRows, emptyLearning, toCostsQuery, toLearningRequest,
} from "./assignments.ts";
import type { ComparedAgent, PostComparison } from "./assignments.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

test("an agent's page is at its id, escaped", () => {
  assert.equal(agentPath("lead"), "/agents/lead");
  assert.equal(agentPath("a b"), "/agents/a%20b");
});

test("the agents' page is at /agents, and an agent's page is under it", () => {
  assert.equal(organisationPath(), "/agents");
  assert.ok(agentPath("lead").startsWith(`${organisationPath()}/`));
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
  assert.deepEqual(agentTabs(3, 2, 1, 4, 5, 6, 7, FR_TONGUE).map((t) => [t.id, t.label]), [
    ["assignments", "Missions · 3"], ["delegations", "Délégations · 5"], ["versions", "Versions · 2"], ["skills", "Skills · 6"], ["documents", "Documents · 7"], ["costs", "Coûts"], ["comparison", "Comparaison · 1"], ["instructions", "Instructions"],
    ["learning", "Apprentissage · 4"],
  ]);
});

test("a command per view, each showing it, and one that opens « Apprendre de ses missions »", () => {
  assert.deepEqual(AGENT_COMMANDS.list.map((c) => [c.id, c.keys]), [
    ["agent.assignments", ["a"]], ["agent.delegations", ["d"]], ["agent.versions", ["v"]], ["agent.skills", ["k"]], ["agent.documents", ["m"]], ["agent.costs", ["c"]], ["agent.window.7", ["w 7"]], ["agent.window.30", ["w 3"]],
    ["agent.window.90", ["w 9"]], ["agent.window.all", ["w a"]], ["agent.comparison", ["o"]], ["agent.instructions", ["i"]],
    ["agent.learning", ["p"]], ["agent.learn", ["l"]],
  ]);
  const shown: string[] = [];
  const acts = agentActs((t) => shown.push(t), () => shown.push("learn"), (w) => shown.push(`window ${w}`));
  acts["agent.versions"]();
  acts["agent.skills"]();
  acts["agent.documents"]();
  acts["agent.comparison"]();
  acts["agent.instructions"]();
  acts["agent.assignments"]();
  acts["agent.learning"]();
  acts["agent.learn"]();
  acts["agent.delegations"]();
  acts["agent.costs"]();
  acts["agent.window.7"]();
  acts["agent.window.all"]();
  assert.deepEqual(shown, ["versions", "skills", "documents", "comparison", "instructions", "assignments", "learning", "learn", "delegations", "costs", "window 7", "window all"]);
});

test("a learning reads the assignments of its version now by default, and is sent the count only for the last ones", () => {
  assert.deepEqual(emptyLearning(), { among: "version", last: 5 });
  assert.deepEqual(toLearningRequest({ among: "last", last: 3 }), { among: "last", last: 3 });
  assert.deepEqual(toLearningRequest({ among: "all", last: 3 }), { among: "all" });
  assert.deepEqual(LEARNING_AMONG.map((a) => a.id), ["version", "last", "all"]);
});

test("a proposal says whether it makes a new version and what it changes, and the Director's decision", () => {
  assert.equal(agentProposalMakes({ version: true, changes: ["instructions", "disallowed_tools"] }, FR_TONGUE), "Nouvelle version : instructions, outils interdits");
  assert.match(agentProposalMakes({ version: false, changes: [] }, FR_TONGUE), /^Même version/);
  assert.deepEqual(agentProposalDecision("", FR_TONGUE), { label: "en attente du Directeur", tone: "warn" });
  assert.deepEqual(agentProposalDecision("accepted", FR_TONGUE), { label: "acceptée", tone: "ok" });
  assert.deepEqual(agentProposalDecision("refused", FR_TONGUE), { label: "refusée", tone: "neutral" });
});

const tally = { assignments: 2, finished: 1, outcomes: { success: 1 }, cost_usd: 1.5, work_s: 600, interventions: 1 };
const compared = (o: Partial<ComparedAgent>): ComparedAgent => ({ agent: "satie", name: "", weight: 1, share: 50, versions: [], ...tally, ...o });

test("a post's comparison is a row per agent, by its name, then one per version under it, newest first", () => {
  const post: PostComparison = {
    scope: "desk:1", scope_name: "Le guichet", post: "Chef du guichet", function: "handler",
    agents: [compared({ name: "Satie", versions: [{ number: 2, ...tally }, { number: 1, ...tally, finished: 0 }] }), compared({ agent: "poulenc" })],
  };
  assert.deepEqual(comparedRows(post).map((r) => [r.key, r.label, r.version, r.share, r.finished]), [
    ["satie", "Satie", 0, 50, 1], ["satie-v2", "v2", 2, 50, 1], ["satie-v1", "v1", 1, 50, 0], ["poulenc", "poulenc", 0, 50, 1],
  ]);
});

test("the outcomes are said in words, an unknown one as it is", () => {
  assert.equal(comparedOutcomes({ success: 2, failure: 1 }, FR_TONGUE), "2 réussies · 1 échouée");
  assert.equal(comparedOutcomes({ abandon: 1 }, FR_TONGUE), "1 abandon");
  assert.equal(comparedOutcomes({}, FR_TONGUE), "—");
});

test("the window of the costs is in the URL, 30 days when none; the gateway is asked the first day, or none, or all", () => {
  assert.equal(costWindow({}), "30");
  assert.equal(costWindow({ window: "7" }), "7");
  assert.equal(costWindow({ window: "all" }), "all");
  assert.equal(costWindow({ window: "12" }), "30");
  assert.deepEqual(costWindowQuery("30"), {});
  assert.deepEqual(costWindowQuery("90"), { window: "90" });
  const today = new Date("2026-11-12T10:00:00Z");
  assert.deepEqual(toCostsQuery("30", today), {});
  assert.deepEqual(toCostsQuery("7", today), { since: "2026-11-06" });
  assert.deepEqual(toCostsQuery("90", today), { since: "2026-08-15" });
  assert.deepEqual(toCostsQuery("all", today), { since: "" });
});

test("the bars of the costs: a range each, with its sessions, and a day each, with its dollars", () => {
  const c = {
    sessions: { count: 2, mean_usd: 1, median_usd: 1, p90_usd: 1, histogram: [{ low: 1, high: 2, count: 2 }] },
    series: [{ day: "2026-11-09", sessions: 2, cost_usd: 2 }],
  } as unknown as Parameters<typeof costBars>[0];
  assert.deepEqual(costBars(c, FR_TONGUE), [{ key: 0, label: "$1.00 à $2.00", value: 2, text: "2" }]);
  assert.deepEqual(costDays(c, FR_TONGUE), [{ key: "2026-11-09", label: "2026-11-09", value: 2, text: "$2.00 · 2 session(s)" }]);
});

test("a conversation's place is « instance » for the Director's own, the name the brick gives its owner for another, the owner's key when none", () => {
  assert.equal(agentPlace("director", {}, FR_TONGUE), "instance");
  assert.equal(agentPlace("site:b", { "site:b": "Deux" }, FR_TONGUE), "Deux");
  assert.equal(agentPlace("site:c", { "site:b": "Deux" }, FR_TONGUE), "site:c");
});
