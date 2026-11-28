import { test } from "node:test";
import assert from "node:assert/strict";
import { relationsFixture } from "../../../../test/relations.ts";
import { isDirectorKey, roleHues } from "../../../../app/utils/role.ts";
import { cardHues } from "./cardRelations.ts";
import { cardTree } from "./cardTree.ts";

// What the Session layer's tree view makes of this tree (its pairs, its columns) is seen through the card's page, in Dashboard.test.ts: a layer
// imports nothing from another.
const { T, party, exchange, message, card, staircase } = relationsFixture;

test("a session per assignment: the card's handler, then its delegations in the order they came in; the Director and the others are not sessions", () => {
  const r = card(3);
  r.parties.push(party("engine:sweep", { name: "balayage", kind: "other", depth: 0, runs: [] }) as never);
  const t = cardTree(r);
  assert.deepEqual(t.sessions.map((s) => s.id), ["assignment:1", "assignment:2", "assignment:3", "assignment:4"]);
  assert.deepEqual(t.sessions.map((s) => [s.name, s.role, s.depth]), [["card-42", "card-handler", 0], ["d1", "architect", 1], ["d2", "reviewer", 1], ["d3", "architect", 1]]);
  assert.equal(t.root, "assignment:1");
  assert.deepEqual(t.sessions.map((s) => s.owner), ["card:42", "assignment:1", "assignment:1", "assignment:1"]);
});

test("an exchange of a delegation with its owner is a link, with the reading's counts and its messages in order; the Director's is none", () => {
  const t = cardTree(staircase());
  assert.deepEqual(t.links.map((l) => [l.owner, l.session, l.down, l.up]), [["assignment:1", "assignment:2", 1, 1], ["assignment:1", "assignment:3", 1, 0], ["assignment:1", "assignment:4", 1, 0]]);
  assert.deepEqual(t.sessions.map((s) => s.link), [null, 0, 1, 2], "each session knows the link to its owner");
  assert.deepEqual(t.links[0]!.steps.map((s) => s.run), [null, null], "messages only: the reading holds no result");
  const said = new Map(t.messages.map((m) => [m.id, m]));
  assert.deepEqual(t.links[0]!.steps.map((s) => said.get(s.message!)!.body), ["m1", "m4"]);
  assert.equal(t.messages.find((m) => isDirectorKey(m.sender))!.link, null);
  assert.deepEqual(t.messages.filter((m) => m.link === 0).map((m) => m.body), ["m1", "m4"]);
});

test("a message is an arrow from its sender to its receiver, whole: the brief it began with comes before its text; a message not read is pending", () => {
  const r = card(1);
  r.messages[1] = message("m1", "assignment:1", "assignment:2", { text: "fais A", preamble: "Tu es d1.", delivered_at: null, run: null }) as never;
  const t = cardTree(r);
  const m = t.messages.find((x) => x.session === "assignment:2")!;
  assert.deepEqual([m.sender, m.session, m.body, m.state, m.run, m.delivered_at], ["assignment:1", "assignment:2", "Tu es d1.\n\nfais A", "pending", null, null]);
  assert.equal(t.messages[0]!.state, "delivered");
});

test("the journal of a delegation goes up to the Director, outside any link", () => {
  const r = card(1);
  r.messages.push(message("j7", "assignment:1", "director", { kind: "journal", label: "plan", text: "plan prêt", at: T(9) }) as never);
  r.exchanges[0]!.messages.push("j7");
  const up = cardTree(r).messages.find((m) => m.session === "director")!;
  assert.deepEqual([up.sender, up.link, up.body], ["assignment:1", null, "plan prêt"]);
});

test("what the engine said stays a message of the tree, from a sender that is no session, with its name", () => {
  const r = card(1);
  r.parties.push(party("engine:sweep", { name: "balayage", kind: "other", depth: 0, runs: [] }) as never);
  r.messages.push(message("m8", "engine:sweep", "assignment:1", { sender_name: "balayage", text: "réveil", at: T(8) }) as never);
  r.exchanges.push(exchange("engine:sweep", "assignment:1", ["m8"]) as never);
  const t = cardTree(r);
  assert.deepEqual(t.messages.filter((m) => m.sender === "engine:sweep").map((m) => [m.sender_name, m.link]), [["balayage", null]]);
  assert.equal(t.sessions.some((s) => s.id === "engine:sweep"), false);
});

test("a run is a bar: its number and its times; the status of the session follows the party's state", () => {
  const t = cardTree(staircase());
  const root = t.sessions[0]!, d1 = t.sessions[1]!;
  assert.deepEqual(root.runs.map((x) => [x.n, x.status, x.ended_at === null]), [[1, "done", false], [2, "running", true]]);
  assert.deepEqual([root.status, d1.status], ["running", "done"]);
});

test("the tree costs what the reading says: a session alone, then with everything below it; counts of runs and of those running", () => {
  const t = cardTree(staircase());
  assert.deepEqual(t.sessions.map((s) => [s.cost_usd, s.tree_cost_usd]), [[4, 4 + 1 + 2 + 3], [1, 1], [2, 2], [3, 3]]);
  assert.deepEqual([t.counts.sessions, t.counts.runs, t.counts.running, t.counts.cost_usd], [4, 5, 3, 10]);
});

test("the tree's columns list the roles in the star's order, so that both give a role the same colour (the Director and the others, with no role, take none)", () => {
  const r = card(6);
  r.parties.push(party("engine:sweep", { name: "balayage", kind: "other", depth: 0, runs: [] }) as never);
  const columns = ["", ...cardTree(r).sessions.map((s) => s.role), ""];   // the Director, the sessions, those from outside: the tree view's columns
  const tree = roleHues(columns), star = cardHues(r);
  for (const p of r.parties) if (p.role) assert.equal(tree.get(p.role), star.get(p.role), p.role);
});

test("a steward comes after the missions in the star's colours: no mission's colour moves, and a role in both keeps its one", () => {
  const before = cardHues(card(3));
  const r = card(3);
  r.parties.push(party("assignment:9", { kind: "steward", role: "lander", owner: "board:42", depth: 0 }) as never, party("assignment:10", { kind: "steward", role: "architect", owner: "board:42", depth: 0 }) as never);
  const after = cardHues(r);
  for (const [role, hue] of before) assert.equal(after.get(role), hue, role);
  assert.ok(after.has("lander") && after.get("lander") !== undefined && ![...before.values()].includes(after.get("lander")!));
  assert.equal(after.size, before.size + 1, "architect is already a mission's: one role, one colour");
  const columns = ["", ...cardTree(r).sessions.map((s) => s.role), ""];
  for (const [role, hue] of roleHues(columns)) assert.equal(after.get(role), hue, role);
});
