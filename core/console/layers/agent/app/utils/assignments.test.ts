import { test } from "node:test";
import assert from "node:assert/strict";
import {
  agentPlace,
  AGENT_COMMANDS, LEARNING_AMONG, agentActs, agentPath, organisationPath, agentTab, agentTabQuery, agentVersion, lineDiff, listChange, agentTabs, costWindow, costWindowQuery,
  emptyLearning, instanceStewardPath, toCostsQuery, toLearningRequest, type AgentListing, type AgentTab,
} from "./assignments.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const COUNTS = { missions: 0, versions: 0, given: 0, skills: 0, missing: 0, documents: 0, connectors: { count: "4", problems: 0 } };

test("an agent's page is at its id, escaped", () => {
  assert.equal(agentPath("lead"), "/agents/lead");
  assert.equal(agentPath("a b"), "/agents/a%20b");
});

test("the agents' page is at /agents, and an agent's page is under it", () => {
  assert.equal(organisationPath(), "/agents");
  assert.ok(agentPath("lead").startsWith(`${organisationPath()}/`));
});

test("the version open on its Versions view is in the URL, a whole number from 1, else none", () => {
  assert.equal(agentVersion({ view: "versions", version: "2" }), 2);
  assert.equal(agentVersion({ view: "versions" }), null);
  for (const odd of ["0", "-1", "1.5", "x", ""]) assert.equal(agentVersion({ view: "versions", version: odd }), null);
  assert.equal(agentVersion({ view: "costs", version: "2" }), null);
});

test("its view is in the URL: its assignments by default, its instructions or its versions when asked", () => {
  assert.equal(agentTab({}), "assignments");
  assert.equal(agentTab({ view: "versions" }), "versions");
  assert.equal(agentTab({ view: "instructions" }), "instructions");
  assert.equal(agentTab({ view: "learning" }), "assignments");
  assert.equal(agentTab({ view: "delegations" }), "delegations");
  assert.equal(agentTab({ view: "autre" }), "assignments");
  assert.deepEqual(agentTabQuery("assignments"), {});
  assert.deepEqual(agentTabQuery("versions"), { view: "versions" });
  const said = agentTabs({ ...COUNTS, missions: 3, versions: 2, given: 5, skills: 6, documents: 7 }, "assignments", FR_TONGUE);
  assert.deepEqual(said.filter((t) => !t.more).map((t) => [t.id, t.label]), [["assignments", "Missions · 3"], ["delegations", "Délégations · 5"], ["costs", "Coûts"], ["instructions", "Instructions"]]);
  assert.deepEqual(said.filter((t) => t.more).map((t) => [t.id, t.label]), [["versions", "Versions · 2"], ["skills", "Skills · 6"], ["connectors", "Connecteurs · 4"], ["documents", "Documents · 7"]]);
});

test("an agent that gave no delegation has no tab for them, unless it is the one open", () => {
  const ids = (tab: AgentTab) => agentTabs(COUNTS, tab, FR_TONGUE).map((t) => t.id);
  assert.equal(ids("assignments").includes("delegations"), false);
  assert.equal(ids("delegations").includes("delegations"), true);
});

test("the skills the instance does not hold are said apart from those the agent has", () => {
  const skills = (n: number, missing: number) => agentTabs({ ...COUNTS, skills: n, missing }, "skills", FR_TONGUE).find((t) => t.id === "skills")!.label;
  assert.equal(skills(3, 3), "Skills · 0 · 3 absents");
  assert.equal(skills(3, 1), "Skills · 2 · 1 absent");
  assert.equal(skills(3, 0), "Skills · 3");
});

test("the page of the agent that keeps the instance is its post's holder's, none when nobody holds it", () => {
  const places = (fn: string) => ({ places: [{ scope: "instance", name: "", agents: [{ agent: "k7m2qx", posts: [{ post: "", function: fn }], recruit: false }] }] }) as unknown as AgentListing;
  assert.equal(instanceStewardPath(places("instance-steward")), "/agents/k7m2qx");
  assert.equal(instanceStewardPath(places("handler")), "");
  assert.equal(instanceStewardPath(null), "");
});

test("a command per view, each showing it, and one that opens « Apprendre de ses missions »", () => {
  assert.deepEqual(AGENT_COMMANDS.list.map((c) => [c.id, c.keys]), [
    ["agent.assignments", ["a"]], ["agent.delegations", ["d"]], ["agent.versions", ["v"]], ["agent.skills", ["k"]], ["agent.connectors", ["n"]], ["agent.documents", ["m"]], ["agent.costs", ["c"]], ["agent.window.7", ["w 7"]], ["agent.window.30", ["w 3"]],
    ["agent.window.90", ["w 9"]], ["agent.window.all", ["w a"]], ["agent.instructions", ["i"]],
    ["agent.edit", ["e"]], ["agent.learn", ["l"]],
  ]);
  const shown: string[] = [];
  const acts = agentActs((t) => shown.push(t), () => shown.push("learn"), (w) => shown.push(`window ${w}`));
  acts["agent.versions"]();
  acts["agent.skills"]();
  acts["agent.documents"]();
  acts["agent.instructions"]();
  acts["agent.assignments"]();
  acts["agent.learn"]();
  acts["agent.delegations"]();
  acts["agent.costs"]();
  acts["agent.window.7"]();
  acts["agent.window.all"]();
  assert.deepEqual(shown, ["versions", "skills", "documents", "instructions", "assignments", "learn", "delegations", "costs", "window 7", "window all"]);
});

test("a learning reads the assignments of its version now by default, and is sent the count only for the last ones", () => {
  assert.deepEqual(emptyLearning(), { among: "version", last: 5 });
  assert.deepEqual(toLearningRequest({ among: "last", last: 3 }), { among: "last", last: 3 });
  assert.deepEqual(toLearningRequest({ among: "all", last: 3 }), { among: "all" });
  assert.deepEqual(LEARNING_AMONG.map((a) => a.id), ["version", "last", "all"]);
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

test("a conversation's place is « instance » for the Director's own, the name the brick gives its owner for another, the owner's key when none", () => {
  assert.equal(agentPlace("director", {}, FR_TONGUE), "instance");
  assert.equal(agentPlace("site:b", { "site:b": "Deux" }, FR_TONGUE), "Deux");
  assert.equal(agentPlace("site:c", { "site:b": "Deux" }, FR_TONGUE), "site:c");
});

test("the Connecteurs tab warns, for sight and for screen readers, only when something is to settle", () => {
  const tab = (problems: number) => agentTabs({ ...COUNTS, connectors: { count: "compte", problems } }, "assignments", FR_TONGUE).find((t) => t.id === "connectors")!;
  assert.equal(tab(0).alert, undefined);
  assert.equal(tab(2).alert, "2 à régler");
  assert.equal(tab(0).label, "Connecteurs · compte");
  assert.equal(agentTab({ view: "connectors" }), "connectors");
});

test("the instructions of two versions differ line by line: kept, removed, added", () => {
  assert.deepEqual(lineDiff("a\nb\nc", "a\nc\nd"), [
    { kind: "same", text: "a" }, { kind: "del", text: "b" }, { kind: "same", text: "c" }, { kind: "add", text: "d" },
  ]);
  assert.deepEqual(lineDiff("", "x"), [{ kind: "add", text: "x" }]);
  assert.deepEqual(lineDiff("a\nb", "a\nc").map((l) => l.kind), ["same", "del", "add"], "a line replaced reads removed, then added");
  assert.ok(lineDiff("a\nb", "a\nb").every((l) => l.kind === "same"));
});

test("a list of permissions changes by what it adds and what it removes; unwritten reads as none", () => {
  assert.deepEqual(listChange(["tdd", "x"], ["x", "review"]), { added: ["review"], removed: ["tdd"] });
  assert.deepEqual(listChange(null, ["Read"]), { added: ["Read"], removed: [] });
  assert.deepEqual(listChange(["a"], ["a"]), { added: [], removed: [] });
});
