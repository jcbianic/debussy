import { test } from "node:test";
import assert from "node:assert/strict";
import { flowFacts, flowKey, flowLayout, FLOW_BOX } from "./boardWorkflow.ts";
import type { BoardFlow } from "./boards.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const st = (id: string, rank: number, more = {}) => ({ id, label: id.toUpperCase(), stage: id, start: false, end: "" as const, rank, line: rank + 3, anywhere: false, entry: [], types: ["work"], steward: "", recruits: [], produces: [], ...more });
const flow: BoardFlow = {
  states: [st("a", 0, { start: true, anywhere: true }), st("b", 1, { entry: [{ kind: "artifact" as const, label: "X", hand: "handler" as const, demandable: [], form: "", forms: [] }] }), st("c", 1, { types: [], end: "failure" }), st("d", 2)],
  edges: [
    { source: "a", target: "b", types: ["work"], back: false },
    { source: "a", target: "c", types: [], back: false },
    { source: "b", target: "d", types: ["work"], back: false },
    { source: "d", target: "b", types: [], back: true },
  ],
  types: [{ id: "work", label: "work", states: ["a", "b", "d"], handler: "", verdicts: [] }],
  flat: true, steward: "", watch: null, unplaced: [], agents: [],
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
  types: [{ id: "work", label: "work", states: ["a", "b", "c"], handler: "", verdicts: [] }],
  flat: false, steward: "", watch: null, unplaced: [], agents: [],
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
const cubic = (d: string) => (d.match(/-?[\d.]+/g) ?? []).map(Number) as [number, number, number, number, number, number, number, number];
const ends = (d: string) => { const [x1, y1, , , , , x2, y2] = cubic(d); return [x1, y1, x2, y2]; };
/** Points along a link's curve, its two ends left out. */
function along(d: string): { x: number; y: number }[] {
  const [x0, y0, x1, y1, x2, y2, x3, y3] = cubic(d);
  return Array.from({ length: 19 }, (_, i) => {
    const t = (i + 1) / 20, u = 1 - t;
    return { x: u ** 3 * x0 + 3 * u * u * t * x1 + 3 * u * t * t * x2 + t ** 3 * x3, y: u ** 3 * y0 + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t ** 3 * y3 };
  });
}
const within = (p: { x: number; y: number }, r: { x: number; y: number; w: number; h: number }) => p.x > r.x && p.x < r.x + r.w && p.y > r.y && p.y < r.y + r.h;

// The case the board needs shown: validation (the first of its zone) goes back to implementation (the second of the zone before),
// with a box under validation in its stack that the return must not pass behind.
test("a return between zones leaves the side of its own source and enters the side of its own target, behind no box", () => {
  const l = flowLayout(landing);
  const at = Object.fromEntries(l.nodes.map((n) => [n.state.id, n]));
  const back = l.links.find((x) => x.key === "val>impl")!;
  assert.deepEqual(ends(back.d), [at.val!.x, at.val!.y + FLOW_BOX.h / 2, at.impl!.x + FLOW_BOX.w, at.impl!.y + FLOW_BOX.h / 2], "from val, to impl");
  const boxes = l.nodes.map((n) => ({ x: n.x, y: n.y, w: FLOW_BOX.w, h: FLOW_BOX.h }));
  assert.deepEqual(along(back.d).filter((p) => boxes.some((r) => within(p, r))), []);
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
  const e = flowLayout({ states: [], edges: [], types: [], stages: [], stage_edges: [], flat: true, steward: "", watch: null, unplaced: [], agents: [] });
  assert.deepEqual([e.nodes, e.links], [[], []]);
});

test("a state says what it takes and where it is come from, a link what types take it", () => {
  const s = flowFacts(flow, "b", FR_TONGUE)!;
  assert.equal(s.title, "B");
  assert.equal(s.line, 4);
  assert.deepEqual(s.lines, ["On y vient de : a, d.", "Types de carte qui y passent : work."]);
  assert.deepEqual(flowFacts(flow, "a", FR_TONGUE)!.lines.slice(0, 2), ["Une carte y naît.", "On y vient de partout."]);
  assert.equal(flowFacts(flow, "c", FR_TONGUE)!.lines[0], "Une carte y a fini, échouée.");
  const e = flowFacts(flow, "d>b", FR_TONGUE)!;
  assert.deepEqual(e.lines, ["Un retour en arrière.", "Aucun type ne la prend.", "Pour entrer en B, le handler : un artefact « X »."]);
  assert.equal(flowFacts(flow, "b>d", FR_TONGUE)!.lines[0], "Types de carte qui la prennent : work.");
  assert.equal(flowFacts(flow, "zz", FR_TONGUE), null);
});

const gated: BoardFlow = {
  ...flow,
  states: [
    ...flow.states.slice(0, 1),
    st("p", 1, {
      entry: [
        { kind: "decision" as const, label: "Verdict de cadrage", hand: "director" as const, demandable: [], form: "", forms: [] },
        { kind: "artifact" as const, label: "Le cadrage", hand: "handler" as const, demandable: [], form: "", forms: [] },
        { kind: "demanded" as const, label: "", hand: "handler" as const, demandable: ["Prototype"] },
        { kind: "children" as const, label: "", hand: "children" as const, demandable: [], form: "", forms: [] },
      ],
    }),
  ],
  edges: [],
};

test("what it takes to enter a state is told by hand, in each language, the file's labels as written, on the link that leads to it (the state's own facts draw it as a list)", () => {
  const into = { ...gated, edges: [{ source: flow.states[0]!.id, target: "p", types: [], back: false }] };
  const key = flowKey(into.edges[0]!);
  assert.equal(flowFacts(into, "p", FR_TONGUE)!.lines.some((l) => l.startsWith("Pour y entrer")), false);
  assert.deepEqual(flowFacts(into, key, FR_TONGUE)!.lines.slice(-1), ["Pour entrer en P, vous : un verdict vert « Verdict de cadrage » ; le handler : un artefact « Le cadrage » et exigeable par vous : Prototype ; les sous-cartes : toutes ses sous-cartes terminées."]);
  assert.match(flowFacts(into, key, tongueOf("en"))!.lines.at(-1)!, /^To enter P, you: a green verdict “Verdict de cadrage” ; the handler: an artifact “Le cadrage” and demandable by you: Prototype ; the sub-cards: all its sub-cards ended\.$/);
});

// Three big steps in a row, the first leading to the last: folded, the link must go round the one between.
const three: BoardFlow = {
  ...grouped,
  states: [st("a", 0, { stage: "s1" }), st("b", 1, { stage: "s2" }), st("c", 2, { stage: "s3" })],
  edges: [],
  stages: [{ id: "s1", label: "Un", states: ["a"] }, { id: "s2", label: "Deux", states: ["b"] }, { id: "s3", label: "Trois", states: ["c"] }].map((g) => ({ ...g, states: [...g.states, `${g.id}-x`] })),
  stage_edges: [{ source: "s1", target: "s2", types: [], back: false }, { source: "s1", target: "s3", types: [], back: false }, { source: "s3", target: "s1", types: [], back: true }],
};

test("a link between zones that skips one goes over it, and a return goes under all of them: through no zone", () => {
  const l = flowLayout(three, "", ["s1", "s2", "s3"]);
  const frame = (id: string) => l.zones.find((z) => z.stage.id === id)!;
  const skip = l.links.find((x) => x.key === "stage:s1>s3")!, back = l.links.find((x) => x.key === "stage:s3>s1")!;
  assert.deepEqual(along(skip.d).filter((p) => within(p, frame("s2"))), [], "forward, over the zone between");
  assert.deepEqual(along(back.d).filter((p) => within(p, frame("s2"))), [], "back, under it");
  assert.ok(along(skip.d).every((p) => p.y >= 0) && ends(skip.d)[1] === frame("s1").y, "over, but inside the drawing: from the top of the zone");
  const next = l.links.find((x) => x.key === "stage:s1>s2")!;
  assert.match(next.d, /^M\d+,\d+ C/);
  assert.equal(ends(next.d)[1], frame("s1").y + frame("s1").h / 2, "a link to the next zone stays a plain curve, side to side");
});
