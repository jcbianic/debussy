import { test } from "node:test";
import assert from "node:assert/strict";
import { flowFacts, flowKey, flowLayout, FLOW_BOX } from "./boardWorkflow.ts";
import type { BoardFlow } from "./boards.ts";

const st = (id: string, rank: number, more = {}) => ({ id, label: id.toUpperCase(), stage: id, start: false, end: "" as const, rank, line: rank + 3, anywhere: false, needs: [], types: ["work"], ...more });
const flow: BoardFlow = {
  states: [st("a", 0, { start: true, anywhere: true }), st("b", 1, { needs: ["un artefact « X »"] }), st("c", 1, { types: [], end: "failure" }), st("d", 2)],
  edges: [
    { source: "a", target: "b", types: ["work"], back: false },
    { source: "a", target: "c", types: [], back: false },
    { source: "b", target: "d", types: ["work"], back: false },
    { source: "d", target: "b", types: [], back: true },
  ],
  types: [{ id: "work", label: "work", states: ["a", "b", "d"] }],
  flat: true,
  stages: ["a", "b", "c", "d"].map((id) => ({ id, label: id.toUpperCase(), states: [id] })),
  stage_edges: [
    { source: "a", target: "b", types: ["work"], back: false },
    { source: "a", target: "c", types: [], back: false },
    { source: "b", target: "d", types: ["work"], back: false },
    { source: "d", target: "b", types: [], back: true },
  ],
};

test("a state sits in the column of its rank, those of one rank one under the other", () => {
  const { nodes, width } = flowLayout(flow);
  const at = Object.fromEntries(nodes.map((n) => [n.state.id, [n.x, n.y]]));
  assert.equal(at.a![0], FLOW_BOX.pad);
  assert.equal(at.b![0], at.c![0]);
  assert.ok(at.c![1]! > at.b![1]!);
  assert.ok(at.d![0]! > at.b![0]!);
  assert.ok(width >= at.d![0]! + FLOW_BOX.w);
});

test("a forward link goes right to left side, one that goes back swings under the boxes", () => {
  const { links } = flowLayout(flow);
  const forward = links.find((l) => l.key === flowKey({ source: "a", target: "b" }))!;
  const back = links.find((l) => l.key === "d>b")!;
  assert.match(forward.d, /^M\d+,\d+ C/);
  const bottom = flowLayout(flow).nodes.find((n) => n.state.id === "d")!.y + FLOW_BOX.h;
  assert.ok(back.d.startsWith(`M${flowLayout(flow).nodes.find((n) => n.state.id === "d")!.x + FLOW_BOX.w / 2},${bottom} `));
});

test("a type lights only its path: the states and the links it takes", () => {
  const { nodes, links } = flowLayout(flow, "work");
  assert.deepEqual(nodes.filter((n) => !n.lit).map((n) => n.state.id), ["c"]);
  assert.deepEqual(links.filter((l) => l.lit).map((l) => l.key), ["a>b", "b>d"]);
  assert.ok(flowLayout(flow).nodes.every((n) => n.lit) && flowLayout(flow).links.every((l) => l.lit));
});

// Two big steps, two small ones each: a>b and c>d stay in their zone, c>d has its return d>c, b>c goes on, d>b goes back.
const grouped: BoardFlow = {
  states: [st("a", 0, { stage: "s1" }), st("b", 1, { stage: "s1" }), st("c", 2, { stage: "s2" }), st("d", 3, { stage: "s2", types: [] })],
  edges: [
    { source: "a", target: "b", types: ["work"], back: false },
    { source: "b", target: "c", types: ["work"], back: false },
    { source: "c", target: "d", types: [], back: false },
    { source: "d", target: "c", types: [], back: true },
    { source: "d", target: "b", types: [], back: true },
  ],
  types: [{ id: "work", label: "work", states: ["a", "b", "c"] }],
  flat: false,
  stages: [{ id: "s1", label: "Un", states: ["a", "b"] }, { id: "s2", label: "Deux", states: ["c", "d"] }],
  stage_edges: [{ source: "s1", target: "s2", types: ["work"], back: false }, { source: "s2", target: "s1", types: [], back: true }],
};
const keys = (l: { links: { key: string }[] }) => l.links.map((x) => x.key);

test("a board with a column of several states has a zone per column, left to right, its states stacked, with their links and returns", () => {
  const l = flowLayout(grouped);
  assert.deepEqual(l.zones.map((z) => [z.stage.id, z.folded]), [["s1", false], ["s2", false]]);
  assert.ok(l.zones[1]!.x >= l.zones[0]!.x + l.zones[0]!.w);
  const at = Object.fromEntries(l.nodes.map((n) => [n.state.id, [n.x, n.y]]));
  assert.equal(at.a![0], at.b![0]);
  assert.ok(at.b![1]! > at.a![1]!);
  assert.ok(at.c![0]! > at.b![0]!);
  assert.deepEqual(keys(l), ["a>b", "b>c", "c>d", "d>c", "d>b"]);  // every state's link, the returns too, none aggregated
  assert.ok(l.nodes.every((n) => n.x >= l.zones.find((z) => z.stage.id === n.state.stage)!.x));
  const zone = l.zones[0]!;
  assert.ok(l.nodes.every((n) => n.y + FLOW_BOX.h <= zone.y + zone.h));
  const back = l.links.find((x) => x.key === "d>c")!, fwd = l.links.find((x) => x.key === "c>d")!;
  assert.ok(fwd.d.startsWith(`M${at.c![0]! + FLOW_BOX.w},`) && back.d.startsWith(`M${at.d![0]},`), "within a zone, forward on its right side, a return on its left");
});

test("a folded zone is one box and the links that go through it are one per pair of zones, the returns inside it gone", () => {
  const l = flowLayout(grouped, "", ["s1"]);
  assert.deepEqual(l.zones.map((z) => z.folded), [true, false]);
  assert.ok(l.zones[0]!.h < flowLayout(grouped).zones[0]!.h);
  assert.deepEqual(l.nodes.map((n) => n.state.id), ["c", "d"]);
  assert.deepEqual(keys(l), ["c>d", "d>c", "stage:s1>s2", "stage:s2>s1"]);
  assert.equal(l.links.find((x) => x.key === "stage:s2>s1")!.edge.back, true);
  assert.deepEqual(keys(flowLayout(grouped, "", ["s1", "s2"])), ["stage:s1>s2", "stage:s2>s1"]);
  assert.deepEqual(flowLayout(grouped, "", ["s1", "s2"]).nodes, []);
});

// The case the board needs shown: validation (the first of its zone) goes back to implementation (the second of the zone before).
const landing: BoardFlow = {
  ...grouped,
  states: [st("idea", 0, { stage: "s1" }), st("impl", 1, { stage: "s1" }), st("val", 2, { stage: "s2" }), st("done", 3, { stage: "s2" })],
  edges: [{ source: "impl", target: "val", types: [], back: false }, { source: "val", target: "impl", types: [], back: true }],
  stage_edges: [{ source: "s1", target: "s2", types: [], back: false }, { source: "s2", target: "s1", types: [], back: true }],
};
const ends = (d: string) => (d.match(/^M(\d+),(\d+) C.* (\d+),(\d+)$/) ?? []).slice(1).map(Number);

test("a return between zones leaves the bottom of its own source and enters the bottom of its own target", () => {
  const l = flowLayout(landing);
  const at = Object.fromEntries(l.nodes.map((n) => [n.state.id, n]));
  const [x1, y1, x2, y2] = ends(l.links.find((x) => x.key === "val>impl")!.d);
  assert.deepEqual([x1, y1], [at.val!.x + FLOW_BOX.w / 2, at.val!.y + FLOW_BOX.h], "from val, not from the lowest box of its zone");
  assert.deepEqual([x2, y2], [at.impl!.x + FLOW_BOX.w / 2, at.impl!.y + FLOW_BOX.h]);
});

test("a link is forward or back as its zones stand, whatever its states' order", () => {
  const swapped: BoardFlow = { ...landing, stages: [landing.stages[1]!, landing.stages[0]!] };  // the zone of `val` now comes first
  const l = flowLayout(swapped);
  const at = Object.fromEntries(l.nodes.map((n) => [n.state.id, n]));
  const forward = ends(l.links.find((x) => x.key === "val>impl")!.d);  // to the zone on its right: out of the right side, in at the left
  assert.deepEqual(forward.slice(0, 2), [at.val!.x + FLOW_BOX.w, at.val!.y + FLOW_BOX.h / 2]);
  assert.deepEqual(forward.slice(2), [at.impl!.x, at.impl!.y + FLOW_BOX.h / 2]);
});

test("a type lights the zones and the aggregated links its path goes through", () => {
  const l = flowLayout(grouped, "work", ["s1", "s2"]);
  assert.deepEqual(l.zones.map((z) => z.lit), [true, true]);
  assert.deepEqual(l.links.map((x) => [x.key, x.lit]), [["stage:s1>s2", true], ["stage:s2>s1", false]]);
  assert.deepEqual(flowLayout({ ...grouped, states: grouped.states.map((s) => ({ ...s, types: [] })) }, "work").zones.map((z) => z.lit), [false, false]);
});

test("a board whose columns hold one state each stays flat: no zone, a box in the column of its rank", () => {
  const l = flowLayout(flow);
  assert.deepEqual(l.zones, []);
  assert.equal(l.nodes.length, 4);
});

test("an empty workflow is an empty page", () => {
  const e = flowLayout({ states: [], edges: [], types: [], stages: [], stage_edges: [], flat: true });
  assert.deepEqual([e.nodes, e.links], [[], []]);
});

test("a state says what it takes and where it is come from, a link what types take it", () => {
  const s = flowFacts(flow, "b")!;
  assert.equal(s.title, "B");
  assert.equal(s.line, 4);
  assert.deepEqual(s.lines, ["On y vient de : a, d.", "Il faut un artefact « X ».", "Types de carte qui y passent : work."]);
  assert.deepEqual(flowFacts(flow, "a")!.lines.slice(0, 3), ["Une carte y naît.", "On y vient de partout.", "Rien n'est exigé pour y entrer."]);
  assert.equal(flowFacts(flow, "c")!.lines[0], "Une carte y a fini, échouée.");
  const e = flowFacts(flow, "d>b")!;
  assert.deepEqual(e.lines, ["Un retour en arrière.", "Aucun type ne la prend.", "Pour entrer en B : un artefact « X »."]);
  assert.equal(flowFacts(flow, "b>d")!.lines[0], "Types de carte qui la prennent : work.");
  assert.equal(flowFacts(flow, "zz"), null);
});
