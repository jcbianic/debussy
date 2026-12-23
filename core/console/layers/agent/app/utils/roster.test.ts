import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { postSaid } from "../../../../app/utils/post.ts";
import { agentRoster as rosterOf, nextRosterSort, rosterCounts, rosterQuery, rosterState, type RosterState } from "./roster.ts";
import type { AgentListing, AgentView } from "./assignments.ts";

const FR = tongueOf("fr");
const EN = tongueOf("en");
const agentRoster = (listing: AgentListing, state: RosterState) => rosterOf(listing, state, FR);

const agent = (id: string, o: Partial<AgentView> = {}): AgentView =>
  ({
    id, declared_by: ["instance"], name: "", face: "", personality: "", title: "", instructions: "", model: "", effort: "", skills: [], allowed_tools: [],
    disallowed_tools: [], error: "", department: "", assignments: 0, cost_usd: 0, ...o, shown: o.shown || o.name || id,
  }) as AgentView;

type Place = AgentListing["places"][number];
const place = (scope: string, scope_name: string, agents: Place["agents"]): Place => ({ scope, scope_name, agents });
const holds = (id: string, ...posts: string[]) => ({ agent: id, posts: posts.map((post) => ({ post, function: "f", function_name: "F", requests: "" })), recruit: false });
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
  const r = agentRoster(WORLD, rosterState({}));
  assert.deepEqual(r.places.map((p) => [p.scope, p.name]), [["instance:i", "Medicis"], ["b:1", "Un"], ["b:2", "Deux"]]);
  assert.deepEqual(r.groups.map((g) => [g.department, g.rows.map((x) => x.agent.id)]), [["Dev", ["ravel", "satie", "idle"]], ["", ["cage"]]]);
  const [ravel, satie] = r.groups[0]!.rows;
  assert.deepEqual(ravel!.cells, [{ post: "Steward" }, { post: "Build" }, { team: true }]);
  assert.deepEqual(satie!.cells, [null, null, { post: "Task" }]);
});

test("a department's cost is the sum of its agents'; an agent with no post and no mission is said so and counted, the registry's entries apart", () => {
  const r = agentRoster(WORLD, rosterState({}));
  assert.equal(r.groups[0]!.cost, 3.25);
  assert.deepEqual(r.groups[0]!.rows.map((x) => x.free), ["", "", "idle"]);
  assert.deepEqual(r.counts, { agents: 4, departments: 1, idle: 1 });
});

test("an agent with no post that missions came to is normal, never an alert: only one with neither a post nor a mission is, and the header counts those", () => {
  const r = agentRoster(listing([agent("viv", { name: "Vivaldi", assignments: 59 }), agent("zed", { name: "Zed" }), agent("bach", { name: "Bach" })], [place("b:1", "Un", [holds("bach", "Build")])]), rosterState({}));
  assert.deepEqual(r.groups[0]!.rows.map((x) => [x.agent.name, x.free]), [["Bach", ""], ["Vivaldi", "delegated"], ["Zed", "idle"]]);
  assert.equal(rosterCounts(r.counts, FR), "3 agents · 0 département · 1 sans poste ni mission");
  assert.equal(rosterCounts({ agents: 1, departments: 2, idle: 0 }, EN), "1 agent · 2 departments");
});

test("a cell is the post in the reader's language, as `postSaid` says it (its words: `post.test.ts`)", () => {
  const at = (post: string, of: string): Place["agents"][number] => ({ agent: "a", posts: [{ post, function: of, function_name: "F", requests: "" }], recruit: false });
  const world = listing([agent("a")], [place("b:1", "Un", [at("work", "handler")]), place("b:2", "Deux", [at("Atterrissage", "stage-steward")])]);
  const cells = (tongue: typeof FR) => rosterOf(world, rosterState({}), tongue).groups[0]!.rows[0]!.cells;
  assert.deepEqual(cells(FR), [{ post: postSaid({ function: "handler", post: "work" }, FR) }, { post: "Garde l'état « Atterrissage »" }]);
  assert.deepEqual(cells(EN), [{ post: postSaid({ function: "handler", post: "work" }, EN) }, { post: "Keeps the “Atterrissage” state" }]);
});

test("an agent says how many of its skills the instance does not hold, and the team's cost is the sum of what is shown", () => {
  const r = agentRoster(listing([agent("a", { skills_missing: ["tdd", "x", "y"], cost_usd: 1 }), agent("b", { department: "Dev", cost_usd: 2 })]), rosterState({}));
  assert.deepEqual(r.groups.flatMap((g) => g.rows.map((x) => [x.agent.id, x.missing])), [["b", 0], ["a", 3]]);
  assert.equal(r.cost, 3);
  assert.equal(agentRoster(WORLD, rosterState({ place: "b:2" })).cost, 3);
});

test("an entry of the registry with no file and no post is apart, with its count and cost", () => {
  const r = agentRoster(WORLD, rosterState({}));
  assert.deepEqual(r.registry.entries.map((e) => [e.id, e.assignments, e.cost]), [["ghost", 3, 4]]);
  assert.equal(r.registry.cost, 4);
  const held = agentRoster(listing([agent("g", { declared_by: [] })], [place("b:1", "Un", [team("g")])]), rosterState({}));
  assert.deepEqual(held.registry.entries, []);
  assert.equal(held.groups[0]!.rows.length, 1);
});

test("two agents with the same shown name each say whom they share it with", () => {
  const r = agentRoster(listing([agent("a1", { name: "Ravel" }), agent("b2", { name: "Ravel" }), agent("c3", { name: "Cage" })]), rosterState({}));
  const rows = r.groups[0]!.rows;
  assert.deepEqual(rows.map((x) => x.sameName), [[], ["b2"], ["a1"]]);
});

test("an agent file that does not read is warned of, with its file and its error", () => {
  const r = agentRoster(listing([agent("ravel", { error: "ligne 9 : effort inconnu" }), agent("satie")]), rosterState({}));
  assert.deepEqual(r.unreadable, [{ id: "ravel", shown: "ravel", file: "agents/ravel.toml", error: "ligne 9 : effort inconnu" }]);
  assert.deepEqual(agentRoster(listing([agent("satie")]), rosterState({})).unreadable, []);
});

test("the second line of an agent is its title, else « model · effort », else nothing", () => {
  const rows = agentRoster(WORLD, rosterState({})).groups[0]!.rows;
  assert.deepEqual(rows.map((x) => x.line), ["Développeur", "opus · high", ""]);
});

test("a place restricts the rows to those who hold something there; one that is unknown restricts nothing; the counts stay the team's", () => {
  const r = agentRoster(WORLD, rosterState({ place: "b:2" }));
  assert.deepEqual(r.groups.map((g) => g.rows.map((x) => x.agent.id)), [["ravel", "satie"]]);
  assert.equal(r.groups[0]!.cost, 3);
  assert.deepEqual(r.counts, { agents: 4, departments: 1, idle: 1 });
  assert.equal(agentRoster(WORLD, rosterState({ place: "b:9" })).groups.length, 2);
  assert.equal(agentRoster(WORLD, rosterState({ place: "b:2" })).place, "b:2");
  assert.equal(agentRoster(WORLD, rosterState({ place: "b:9" })).place, "");
});

test("the place is the URL's, and the URL says none for all the places", () => {
  assert.equal(rosterState({ place: "b:2" }).place, "b:2");
  assert.equal(rosterState({ place: ["b:2", "b:1"] }).place, "b:2");
  assert.equal(rosterState({}).place, "");
  assert.deepEqual(rosterQuery({ view: "list", place: "x", other: "1" }, { place: "b:1", sort: { key: "agent", asc: true } }), { other: "1", place: "b:1" });
  assert.deepEqual(rosterQuery({ place: "x" }, rosterState({})), {});
});

test("the line's tooltip is the role's description, and nothing for the fallback « model · effort »", () => {
  const rows = agentRoster(listing([agent("a", { name: "A", title: "PO", description: "Tient le backlog." }), agent("b", { name: "B", model: "opus", description: "ignorée" })]), rosterState({})).groups.flatMap((g) => g.rows);
  assert.deepEqual(rows.map((x) => x.hint), ["Tient le backlog.", ""]);
});

const ids = (r: ReturnType<typeof agentRoster>) => r.groups.map((g) => g.rows.map((x) => x.agent.id));
const sorted = (key: string, asc: boolean, place = "") => agentRoster(WORLD, { place, sort: { key, asc } });

test("492:C1 by default the order is the shown name then the id, and the roster says so", () => {
  const r = agentRoster(WORLD, rosterState({}));
  assert.deepEqual(r.sort, { key: "agent", asc: true });
  assert.deepEqual(ids(r), [["ravel", "satie", "idle"], ["cage"]]);
});

test("492:C2 492:C4 492:C8 the cost sorts inside each department, dearest first when descending; the name then the id break ties either way", () => {
  assert.deepEqual(ids(sorted("cost", false))[0], ["ravel", "satie", "idle"]);
  assert.deepEqual(ids(sorted("cost", true))[0], ["idle", "satie", "ravel"]);
  const tie = listing([agent("b2", { name: "Ravel", cost_usd: 1 }), agent("a1", { name: "Ravel", cost_usd: 1 }), agent("c3", { name: "Cage", cost_usd: 1 })]);
  const at = (asc: boolean) => agentRoster(tie, { place: "", sort: { key: "cost", asc } }).groups[0]!.rows.map((x) => x.agent.id);
  assert.deepEqual(at(false), ["c3", "a1", "b2"]);
  assert.deepEqual(at(true), ["c3", "a1", "b2"]);
});

test("492:C8 « Agent » descending reverses the name then the id", () => {
  assert.deepEqual(ids(sorted("agent", false)), [["idle", "satie", "ravel"], ["cage"]]);
});

test("492:C7 whatever the order, the departments, costs, counts, registry and unreadable files are the same", () => {
  const base = agentRoster(WORLD, rosterState({}));
  for (const [key, asc] of [["cost", false], ["cost", true], ["agent", false]] as const) {
    const r = sorted(key, asc);
    assert.deepEqual(r.groups.map((g) => [g.department, g.cost, g.rows.length]), base.groups.map((g) => [g.department, g.cost, g.rows.length]));
    assert.deepEqual([r.counts, r.registry, r.unreadable], [base.counts, base.registry, base.unreadable]);
  }
});

test("492:C5 an unknown key falls back to the default order, and the roster says the effective one", () => {
  for (const key of ["nope", "b:9"]) {
    const r = agentRoster(WORLD, rosterState({ sort: key }));
    assert.deepEqual(r.sort, { key: "agent", asc: true });
    assert.deepEqual(ids(r), [["ravel", "satie", "idle"], ["cage"]]);
  }
  assert.deepEqual(nextRosterSort(agentRoster(WORLD, rosterState({ sort: "nope" })).sort, "agent"), { key: "agent", asc: false });
});

test("492:C5 492:C8 the address: sort and asc are read (first value, 1 or true); nothing is written for the default, an orphan asc and view go", () => {
  assert.deepEqual(rosterState({ sort: "cost", asc: "1" }), { place: "", sort: { key: "cost", asc: true } });
  assert.deepEqual(rosterState({ sort: ["cost", "agent"], asc: ["true"] }).sort, { key: "cost", asc: true });
  assert.deepEqual(rosterState({ sort: "cost" }).sort, { key: "cost", asc: false });
  assert.deepEqual(rosterState({ asc: "1" }).sort, { key: "agent", asc: true });
  assert.deepEqual(rosterQuery({ view: "list", asc: "1", sort: "x", other: "1" }, rosterState({})), { other: "1" });
  assert.deepEqual(rosterQuery({}, { place: "b:1", sort: { key: "cost", asc: false } }), { place: "b:1", sort: "cost" });
  assert.deepEqual(rosterQuery({}, { place: "", sort: { key: "cost", asc: true } }), { sort: "cost", asc: "1" });
  assert.deepEqual(rosterQuery({}, { place: "", sort: { key: "agent", asc: false } }), { sort: "agent" });
  for (const s of [{ place: "", sort: { key: "agent", asc: true } }, { place: "b:1", sort: { key: "cost", asc: false } }, { place: "", sort: { key: "cost", asc: true } }, { place: "", sort: { key: "agent", asc: false } }]) {
    assert.deepEqual(rosterState(rosterQuery({}, s)), s);
  }
});

test("492:C2 492:C8 the next order: the same key reverses, another starts ascending, the cost descending", () => {
  assert.deepEqual(nextRosterSort({ key: "agent", asc: true }, "agent"), { key: "agent", asc: false });
  assert.deepEqual(nextRosterSort({ key: "agent", asc: true }, "cost"), { key: "cost", asc: false });
  assert.deepEqual(nextRosterSort({ key: "cost", asc: false }, "cost"), { key: "cost", asc: true });
  assert.deepEqual(nextRosterSort({ key: "cost", asc: false }, "agent"), { key: "agent", asc: true });
});

const POSTS = listing(
  [agent("a", { name: "A" }), agent("b", { name: "B" }), agent("c", { name: "C" }), agent("d", { name: "D" }), agent("e", { name: "E" }), agent("f", { name: "F" }), agent("g", { name: "G" })],
  [place("b:1", "Un", [holds("a", "Build"), holds("b", "Arrange"), team("c"), holds("e", "Build"), team("f")]), place("b:2", "Deux", [holds("d", "Task"), holds("g", "Task")])],
);
const order = (key: string, asc: boolean, at = "") => agentRoster(POSTS, { place: at, sort: { key, asc } }).groups[0]!.rows.map((x) => x.agent.id);

test("492:C3 492:C8 a place's column sorts the posts A to Z, then « Équipe », then the empty cells; reversed, the empty cells stay last", () => {
  assert.deepEqual(order("b:1", true), ["b", "a", "e", "c", "f", "d", "g"]);
  assert.deepEqual(order("b:1", false), ["c", "f", "a", "e", "b", "d", "g"]);
});

test("492:C5 a place is a known key; a place the listing lost is the default order", () => {
  assert.deepEqual(agentRoster(POSTS, rosterState({ sort: "b:1", asc: "1" })).sort, { key: "b:1", asc: true });
  assert.deepEqual(agentRoster(POSTS, rosterState({ sort: "b:9", asc: "1" })).sort, { key: "agent", asc: true });
});

test("492:C6 492:C7 the place filter and the sort combine, the subtotals being the filter's alone", () => {
  const r = agentRoster(WORLD, { place: "b:2", sort: { key: "b:1", asc: true } });
  assert.deepEqual(ids(r), [["ravel", "satie"]]);
  assert.equal(r.groups[0]!.cost, 3);
  assert.deepEqual(ids(agentRoster(WORLD, { place: "b:1", sort: { key: "b:2", asc: false } })), [["ravel"], ["cage"]]);
});

test("492:C5 492:C8 the address keeps a place's key: ?sort=b:x&asc=1", () => {
  const s = { place: "", sort: { key: "b:x", asc: true } };
  assert.deepEqual(rosterQuery({}, s), { sort: "b:x", asc: "1" });
  assert.deepEqual(rosterState(rosterQuery({}, s)).sort, s.sort);
});
