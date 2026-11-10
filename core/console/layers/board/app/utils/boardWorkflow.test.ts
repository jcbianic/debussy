import { test } from "node:test";
import assert from "node:assert/strict";
import { flowFacts, flowKey, flowLayout, FLOW_BOX } from "./boardWorkflow.ts";
import type { BoardFlow } from "./boards.ts";

const st = (id: string, rank: number, more = {}) => ({ id, label: id.toUpperCase(), start: false, end: "" as const, rank, line: rank + 3, anywhere: false, needs: [], types: ["work"], ...more });
const flow: BoardFlow = {
  states: [st("a", 0, { start: true, anywhere: true }), st("b", 1, { needs: ["un artefact « X »"] }), st("c", 1, { types: [], end: "failure" }), st("d", 2)],
  edges: [
    { source: "a", target: "b", types: ["work"], back: false },
    { source: "a", target: "c", types: [], back: false },
    { source: "b", target: "d", types: ["work"], back: false },
    { source: "d", target: "b", types: [], back: true },
  ],
  types: [{ id: "work", label: "work", states: ["a", "b", "d"] }],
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

test("an empty workflow is an empty page", () => {
  const e = flowLayout({ states: [], edges: [], types: [] });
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
