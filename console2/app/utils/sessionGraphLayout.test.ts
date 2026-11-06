import { test } from "node:test";
import assert from "node:assert/strict";
import { edgeGeometry, expandGraph, GRAPH_GEO, GRAPH_MEMBER_LIMIT, graphHub, layoutGraph } from "./sessionGraphLayout.ts";
import type { GraphEdge, GraphNode } from "../data/types.ts";

const node = (id: string, col: number, over: Partial<GraphNode> = {}): GraphNode => ({ id, role: "build", label: id, agent: "a", step: "building", state: "done", col, ...over }) as GraphNode;
const edge = (from: string, to: string, over: Partial<GraphEdge> = {}): GraphEdge => ({ id: `${from}>${to}`, from, to, sent: { summary: "s" }, ...over });
const hub = node("orch", 0, { role: "orchestrator", step: "framing" });

test("sans nœud, rien à placer ; le pivot est l'orchestrateur, sinon la première colonne", () => {
  assert.deepEqual(layoutGraph([], [], true), { placed: [], rows: [], height: 0 });
  assert.equal(graphHub([node("b", 2), hub, node("a", 1)])?.id, "orch");
  assert.equal(graphHub([node("b", 2), node("a", 1)])?.id, "a");
});

test("deux sessions de même colonne sont parallèles : même ligne, une à droite et une à gauche", () => {
  const nodes = [hub, node("a", 1), node("b", 1), node("c", 2)];
  const { placed, rows } = layoutGraph(nodes, [], true);
  const by = Object.fromEntries(placed.map((p) => [p.id, p]));
  assert.equal(by.orch!.side, "c");
  assert.equal(by.a!.y, by.b!.y);
  assert.deepEqual([by.a!.side, by.b!.side], ["r", "l"]);
  assert.ok(by.c!.y > by.a!.y);   // la colonne suivante vient en dessous
  assert.equal(rows.length, 2);
});

test("une session déléguée par une autre s'aligne derrière elle, côté et profondeur hérités", () => {
  const nodes = [hub, node("a", 1), node("child", 2)];
  const { placed } = layoutGraph(nodes, [edge("orch", "a"), edge("a", "child")], true);
  const child = placed.find((p) => p.id === "child")!;
  const a = placed.find((p) => p.id === "a")!;
  assert.deepEqual([child.parent, child.side, child.depth], ["a", a.side, 1]);
  assert.ok(child.y > a.y);
});

test("la bande d'étape n'est dite qu'au premier changement d'étape ; les planifiées se masquent", () => {
  const nodes = [hub, node("a", 1, { step: "building" }), node("b", 2, { step: "building" }), node("p", 3, { step: "review", state: "planned" })];
  const all = layoutGraph(nodes, [], true);
  assert.deepEqual(all.rows.map((r) => r.show), [true, false, true]);
  const noPlanned = layoutGraph(nodes, [], false);
  assert.equal(noPlanned.placed.some((p) => p.id === "p"), false);
  assert.equal(noPlanned.rows.length, 2);
});

test("un nœud sans parent connu retombe sous l'orchestrateur ; aucun nœud n'est perdu", () => {
  const nodes = [hub, node("a", 1), node("lost", 2)];
  const { placed } = layoutGraph(nodes, [edge("ghost", "lost")], true);
  assert.equal(placed.length, 3);
  assert.equal(placed.find((p) => p.id === "lost")!.parent, "orch");
});

test("groupes : repliés ils restent un nœud, dépliés ils laissent leurs membres les plus récents (tous sur demande)", () => {
  const members = Array.from({ length: GRAPH_MEMBER_LIMIT + 5 }, (_, i) => node(`m${i}`, 1));
  const memberEdges = members.map((m) => edge("orch", m.id));
  const group = node("grp", 1, { members, memberEdges });
  const edges = [edge("orch", "grp")];
  const folded = expandGraph([hub, group], edges, { expanded: new Set(), olderShown: new Set() });
  assert.deepEqual(folded.nodesAll.map((n) => n.id), ["orch", "grp"]);
  assert.equal(folded.edgesAll.length, 1);
  const open = expandGraph([hub, group], edges, { expanded: new Set(["grp"]), olderShown: new Set() });
  assert.equal(open.nodesAll.length, 1 + GRAPH_MEMBER_LIMIT);
  assert.equal(open.nodesAll.at(-1)!.id, `m${members.length - 1}`);
  assert.equal(open.edgesAll.length, GRAPH_MEMBER_LIMIT);   // seules les arêtes des membres montrés
  assert.equal(expandGraph([hub, group], edges, { expanded: new Set(["grp"]), olderShown: new Set(["grp"]) }).nodesAll.length, 1 + members.length);
  assert.equal(open.everyNode.length, 2 + members.length);
});

test("tracés : une délégation de l'orchestrateur est horizontale, entre deux sessions elle est verticale", () => {
  const { LX, NH } = GRAPH_GEO;
  const nodes = [hub, node("a", 1), node("child", 2)];
  const { placed } = layoutGraph(nodes, [edge("orch", "a"), edge("a", "child")], true);
  const [o, a, c] = ["orch", "a", "child"].map((id) => placed.find((p) => p.id === id)!);
  const fromHub = edgeGeometry(edge("orch", "a"), o!, a!);
  assert.equal(fromHub.cy, a!.y + NH / 2);
  assert.match(fromHub.sent, new RegExp(`^M${LX},`));
  assert.equal(fromHub.dots.length, 2);
  const inner = edgeGeometry(edge("a", "child"), a!, c!);
  assert.deepEqual(inner.dots, []);
  assert.equal(inner.cy, (a!.y + NH + c!.y - 2) / 2);
});
