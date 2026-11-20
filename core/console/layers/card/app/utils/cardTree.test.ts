import { test } from "node:test";
import assert from "node:assert/strict";
import { relationsFixture } from "../../../../test/relations.ts";
import { buildPairs, pairCounts, pairView, partiesOf, sequence, treeHues } from "../../../session/app/utils/sessionTree.ts";
import { cardHues } from "./cardRelations.ts";
import { cardTree } from "./cardTree.ts";

const { T, party, exchange, message, card, staircase } = relationsFixture;

test("a column per party: the Director, the card's orchestrator, then its delegations in the order they came in; the others stand outside", () => {
  const r = card(3);
  r.parties.push(party("engine:sweep", { name: "balayage", kind: "other", depth: 0, runs: [] }) as never);
  const t = cardTree(r);
  assert.deepEqual(t.sessions.map((s) => s.id), ["assignment:1", "assignment:2", "assignment:3", "assignment:4"]);
  assert.deepEqual(t.sessions.map((s) => [s.name, s.role, s.depth]), [["card-42", "orchestrator", 0], ["d1", "architect", 1], ["d2", "reviewer", 1], ["d3", "architect", 1]]);
  assert.equal(t.root, "assignment:1");
  assert.deepEqual([...partiesOf(t).keys()], ["director", "assignment:1", "assignment:2", "assignment:3", "assignment:4"]);
  assert.deepEqual(t.sessions.map((s) => s.owner), ["card:42", "assignment:1", "assignment:1", "assignment:1"]);
});

test("an exchange of a delegation with its owner is a link, with the reading's counts and its messages in order; the Director's is none", () => {
  const r = staircase();
  const t = cardTree(r);
  assert.deepEqual(t.links.map((l) => [l.owner, l.session, l.down, l.up]), [["assignment:1", "assignment:2", 1, 1], ["assignment:1", "assignment:3", 1, 0], ["assignment:1", "assignment:4", 1, 0]]);
  assert.deepEqual(t.sessions.map((s) => s.link), [null, 0, 1, 2], "each session knows the link to its owner");
  assert.deepEqual(t.links[0]!.steps.map((s) => s.run), [null, null], "messages only: the reading holds no result");
  const said = new Map(t.messages.map((m) => [m.id, m]));
  assert.deepEqual(t.links[0]!.steps.map((s) => said.get(s.message!)!.body), ["m1", "m4"]);
  assert.equal(t.messages.find((m) => m.sender === "director")!.link, null);
  assert.deepEqual(buildPairs(t).map((p) => `${p.kind}:${p.a}>${p.b}`), ["link:assignment:1>assignment:2", "link:assignment:1>assignment:3", "link:assignment:1>assignment:4", "director:director>assignment:1"]);
  assert.deepEqual(pairCounts(t, buildPairs(t)[0]!), { down: 1, up: 1, res: 0 });
});

test("a message is an arrow from its sender to its receiver, whole: the brief it began with comes before its text; a message not read is pending", () => {
  const r = card(1);
  r.messages[1] = message("m1", "assignment:1", "assignment:2", { text: "fais A", preamble: "Tu es d1.", delivered_at: null, run: null }) as never;
  const t = cardTree(r);
  const m = t.messages.find((x) => x.session === "assignment:2")!;
  assert.deepEqual([m.sender, m.session, m.body, m.state, m.run, m.delivered_at], ["assignment:1", "assignment:2", "Tu es d1.\n\nfais A", "pending", null, null]);
  assert.equal(t.messages[0]!.state, "delivered");
});

test("the journal of a delegation goes up to the Director, outside any link, and joins the Director's own exchange with it", () => {
  const r = card(1);
  r.messages.push(message("j7", "assignment:1", "director", { kind: "journal", label: "plan", text: "plan prêt", at: T(9) }) as never);
  r.exchanges[0]!.messages.push("j7");
  r.exchanges[0]!.up = 1;
  const t = cardTree(r);
  const up = t.messages.find((m) => m.session === "director")!;
  assert.deepEqual([up.sender, up.link, up.body], ["assignment:1", null, "plan prêt"]);
  const pairs = buildPairs(t), i = pairs.findIndex((p) => p.kind === "director");
  assert.deepEqual(pairCounts(t, pairs[i]!), { down: 1, up: 1, res: 0 });
  const l = sequence(t, pairs);
  assert.deepEqual(l.arrows.filter((a) => a.to === "director").map((a) => a.from), ["assignment:1"]);
});

test("what the engine said is drawn from a column of its own, outside the tree, with its name", () => {
  const r = card(1);
  r.parties.push(party("engine:sweep", { name: "balayage", kind: "other", depth: 0, runs: [] }) as never);
  r.messages.push(message("m8", "engine:sweep", "assignment:1", { sender_name: "balayage", text: "réveil", at: T(8) }) as never);
  r.exchanges.push(exchange("engine:sweep", "assignment:1", ["m8"]) as never);
  const t = cardTree(r);
  const who = partiesOf(t).get("engine:sweep");
  assert.deepEqual([who?.name, who?.inTree], ["balayage", false]);
  assert.equal(sequence(t, buildPairs(t)).columns.at(-1)!.id, "engine:sweep");
  assert.equal(buildPairs(t).some((p) => p.kind === "side" && p.a === "engine:sweep"), true);
});

test("a run is a bar: its number, its times, and the status of the session follows the party's state", () => {
  const r = staircase();
  const t = cardTree(r);
  const root = t.sessions[0]!, d1 = t.sessions[1]!;
  assert.deepEqual(root.runs.map((x) => [x.n, x.status, x.ended_at === null]), [[1, "done", false], [2, "running", true]]);
  assert.deepEqual([root.status, d1.status], ["running", "done"]);
  assert.equal(sequence(t, buildPairs(t)).bars.filter((b) => b.open).length, 3, "the open runs: the orchestrator's second, d2's and d3's");
});

test("the tree costs what the reading says: a session alone, then with everything below it; counts of runs and of those running", () => {
  const t = cardTree(staircase());
  assert.deepEqual(t.sessions.map((s) => [s.cost_usd, s.tree_cost_usd]), [[4, 4 + 1 + 2 + 3], [1, 1], [2, 2], [3, 3]]);
  assert.deepEqual([t.counts.sessions, t.counts.runs, t.counts.running, t.counts.cost_usd], [4, 5, 3, 10]);
});

test("the Tree and the star give a role the same colour: both list the roles in the reading's order", () => {
  const r = card(6);
  const t = cardTree(r), star = cardHues(r), tree = treeHues(t);
  for (const p of r.parties) if (p.role) assert.equal(tree.get(p.role), star.get(p.role), p.role);
  const l = sequence(t, buildPairs(t));
  assert.equal(l.columns.find((c) => c.role === "reviewer")!.hue, star.get("reviewer"));
});
