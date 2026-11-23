import { test } from "node:test";
import assert from "node:assert/strict";
import { agentRoster, rosterPlace, rosterQuery } from "./roster.ts";
import type { AgentListing, AgentView } from "./assignments.ts";

const agent = (id: string, o: Partial<AgentView> = {}): AgentView =>
  ({
    id, declared_by: ["instance"], name: "", face: "", personality: "", title: "", instructions: "", model: "", effort: "", skills: [], allowed_tools: [],
    disallowed_tools: [], error: "", department: "", assignments: 0, cost_usd: 0, ...o, shown: o.shown || o.name || id,
  }) as AgentView;

type Place = AgentListing["places"][number];
const place = (scope: string, scope_name: string, agents: Place["agents"]): Place => ({ scope, scope_name, agents });
const holds = (id: string, ...posts: string[]) => ({ agent: id, posts: posts.map((post) => ({ post, function_name: "F", requests: "" })), recruit: false });
const team = (id: string) => ({ agent: id, posts: [], recruit: true });
const listing = (agents: AgentView[], places: Place[] = []): AgentListing => ({ agents, departments: [], places, posts: [] }) as AgentListing;

const WORLD = listing(
  [
    agent("ravel", { name: "Ravel", department: "Dev", title: "Développeur", cost_usd: 2 }),
    agent("satie", { name: "Satie", department: "Dev", model: "opus", effort: "high", cost_usd: 1 }),
    agent("cage", { name: "Cage", department: "", cost_usd: 0.5 }),
    agent("idle", { name: "Zed", department: "Dev", cost_usd: 0.25 }),
    agent("ghost", { declared_by: [], assignments: 3, cost_usd: 4 }),
  ],
  [
    place("instance:i", "Medicis", [holds("ravel", "Steward")]),
    place("b:1", "Un", [holds("ravel", "Build", "Review"), team("cage")]),
    place("b:2", "Deux", [team("ravel"), holds("satie", "Task")]),
  ],
);

test("one row per agent, under its department, a cell per place: its first post, « Équipe » for a recruit, nothing otherwise", () => {
  const r = agentRoster(WORLD, "");
  assert.deepEqual(r.places.map((p) => [p.scope, p.name]), [["instance:i", "Medicis"], ["b:1", "Un"], ["b:2", "Deux"]]);
  assert.deepEqual(r.groups.map((g) => [g.department, g.rows.map((x) => x.agent.id)]), [["Dev", ["ravel", "satie", "idle"]], ["", ["cage"]]]);
  const [ravel, satie] = r.groups[0]!.rows;
  assert.deepEqual(ravel!.cells, [{ post: "Steward" }, { post: "Build" }, { team: true }]);   // the first post is the priority one; the post wins over the team
  assert.deepEqual(satie!.cells, [null, null, { post: "Task" }]);
});

test("a department's cost is the sum of its agents'; the agents on no place are said so and counted, the registry's entries apart", () => {
  const r = agentRoster(WORLD, "");
  assert.equal(r.groups[0]!.cost, 3.25);
  assert.deepEqual(r.groups[0]!.rows.map((x) => x.noPlace), [false, false, true]);
  assert.deepEqual(r.counts, { agents: 4, departments: 1, noPlace: 1 });   // ghost is no agent of the team; « no department » is no department
});

test("an entry of the registry with no file and no post is apart, with its count and cost", () => {
  const r = agentRoster(WORLD, "");
  assert.deepEqual(r.registry.entries.map((e) => [e.id, e.assignments, e.cost]), [["ghost", 3, 4]]);
  assert.equal(r.registry.cost, 4);
  const held = agentRoster(listing([agent("g", { declared_by: [] })], [place("b:1", "Un", [team("g")])]), "");
  assert.deepEqual(held.registry.entries, []);   // a post or the team makes it of the team, with or without a file
  assert.equal(held.groups[0]!.rows.length, 1);
});

test("two agents with the same shown name each say whom they share it with", () => {
  const r = agentRoster(listing([agent("a1", { name: "Ravel" }), agent("b2", { name: "Ravel" }), agent("c3", { name: "Cage" })]), "");
  const rows = r.groups[0]!.rows;
  assert.deepEqual(rows.map((x) => x.sameName), [[], ["b2"], ["a1"]]);
});

test("an agent file that does not read is warned of, with its file and its error", () => {
  const r = agentRoster(listing([agent("ravel", { error: "ligne 9 : effort inconnu" }), agent("satie")]), "");
  assert.deepEqual(r.unreadable, [{ id: "ravel", shown: "ravel", file: "agents/ravel.toml", error: "ligne 9 : effort inconnu" }]);
  assert.deepEqual(agentRoster(listing([agent("satie")]), "").unreadable, []);
});

test("the second line of an agent is its title, else « model · effort », else nothing", () => {
  const rows = agentRoster(WORLD, "").groups[0]!.rows;
  assert.deepEqual(rows.map((x) => x.line), ["Développeur", "opus · high", ""]);
});

test("a place restricts the rows to those who hold something there; one that is unknown restricts nothing; the counts stay the team's", () => {
  const r = agentRoster(WORLD, "b:2");
  assert.deepEqual(r.groups.map((g) => g.rows.map((x) => x.agent.id)), [["ravel", "satie"]]);
  assert.equal(r.groups[0]!.cost, 3);
  assert.deepEqual(r.counts, { agents: 4, departments: 1, noPlace: 1 });
  assert.equal(agentRoster(WORLD, "b:9").groups.length, 2);
  assert.equal(agentRoster(WORLD, "b:2").place, "b:2");
  assert.equal(agentRoster(WORLD, "b:9").place, "");
});

test("the place is the URL's, and the URL says none for all the places", () => {
  assert.equal(rosterPlace({ place: "b:2" }), "b:2");
  assert.equal(rosterPlace({ place: ["b:2", "b:1"] }), "b:2");
  assert.equal(rosterPlace({}), "");
  assert.deepEqual(rosterQuery({ view: "list", place: "x", other: "1" }, "b:1"), { other: "1", place: "b:1" });   // the former ?view= goes
  assert.deepEqual(rosterQuery({ place: "x" }, ""), {});
});

test("the line's tooltip is the role's description, and nothing for the fallback « model · effort »", () => {
  const rows = agentRoster(listing([agent("a", { name: "A", title: "PO", description: "Tient le backlog." }), agent("b", { name: "B", model: "opus", description: "ignorée" })]), "").groups.flatMap((g) => g.rows);
  assert.deepEqual(rows.map((x) => x.hint), ["Tient le backlog.", ""]);
});
