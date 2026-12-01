import { test } from "node:test";
import assert from "node:assert/strict";
import { layoutNetwork, type NetworkCard } from "./boardNetwork.ts";

const card = (id: number, theme: string, more: Partial<NetworkCard> = {}): NetworkCard => ({ id, theme, parent: 0, asked_from: "", ...more });
const themes = (names: string[]) => names.map((theme) => ({ theme }));
const many = (n: number, names = ["A", "B", "C"]) => Array.from({ length: n }, (_, i) => card(i + 1, names[i % names.length]!));
const dist = (a: { x: number; y: number }, b: { x: number; y: number }) => Math.hypot(a.x - b.x, a.y - b.y);

test("the same input gives the same positions", () => {
  const cards = many(30);
  const a = layoutNetwork(cards, [], themes(["A", "B", "C"]), { seed: 7 });
  const b = layoutNetwork(cards, [], themes(["A", "B", "C"]), { seed: 7 });
  assert.deepEqual(a.nodes, b.nodes);
  assert.deepEqual(a.hulls, b.hulls);
});

test("no node overlaps another", () => {
  const { nodes, radius } = layoutNetwork(many(60), [], themes(["A", "B", "C"]), { seed: 1 });
  for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++) assert.ok(dist(nodes[i]!, nodes[j]!) >= radius * 2 - 0.5, `${nodes[i]!.id} / ${nodes[j]!.id}`);
});

test("each node is nearer the anchor of its theme than any other", () => {
  const { nodes, anchors } = layoutNetwork(many(45), [], themes(["A", "B", "C"]), { seed: 1 });
  for (const n of nodes) {
    const own = dist(n, anchors[n.theme]!);
    for (const [t, a] of Object.entries(anchors)) if (t !== n.theme) assert.ok(own < dist(n, a), `card ${n.id} of ${n.theme} nearer ${t}`);
  }
});

test("one link per parent present, one per card:<n> origin present, no other", () => {
  const cards = [card(1, "A"), card(2, "A", { parent: 1 }), card(3, "B", { parent: 1 }), card(4, "B", { asked_from: "card:2" }), card(5, "B", { asked_from: "card:99" }), card(6, "B", { asked_from: "session:x" })];
  const { links } = layoutNetwork(cards, [], themes(["A", "B"]), { seed: 1 });
  assert.deepEqual(links.map((l) => [l.kind, l.from, l.to]).sort(), [["origin", 2, 4], ["parent", 1, 2], ["parent", 1, 3]]);
});

test("a mother not in the delivered becomes a ghost, a delivered mother does not", () => {
  const cards = [card(1, "A"), card(2, "A", { parent: 1 }), card(3, "A", { parent: 9 })];
  const { ghosts, links, nodes } = layoutNetwork(cards, [{ id: 9 }], themes(["A"]), { seed: 1 });
  assert.deepEqual(ghosts.map((g) => g.id), [9]);
  assert.deepEqual(links.map((l) => [l.kind, l.from, l.to]).sort(), [["parent", 1, 2], ["parent", 9, 3]]);
  assert.equal(nodes.length, 3);
});

test("a ghost mother of several daughters is drawn once; a parent unknown to both is no link", () => {
  const cards = [card(2, "A", { parent: 9 }), card(3, "A", { parent: 9 }), card(4, "A", { parent: 77 })];
  const { ghosts, links } = layoutNetwork(cards, [{ id: 9 }], themes(["A"]), { seed: 1 });
  assert.equal(ghosts.length, 1);
  assert.equal(links.length, 2);
});

test("a lone card sits at the centre", () => {
  const { nodes, width, height } = layoutNetwork([card(1, "A")], [], themes(["A"]), { seed: 1 });
  assert.deepEqual([nodes[0]!.x, nodes[0]!.y], [width / 2, height / 2]);
});

test("a hull per theme, listing its count, around its nodes", () => {
  const { hulls, nodes } = layoutNetwork(many(30), [], themes(["A", "B", "C"]), { seed: 1 });
  assert.deepEqual(hulls.map((h) => [h.theme, h.count]), [["A", 10], ["B", 10], ["C", 10]]);
  for (const h of hulls) {
    assert.ok(h.points.length >= 3);
    const mine = nodes.filter((n) => n.theme === h.theme);
    const cx = mine.reduce((s, n) => s + n.x, 0) / mine.length;
    assert.ok(Math.abs(h.label.x - cx) < 200);
  }
});

test("no card, no drawing", () => {
  const out = layoutNetwork([], [], [], { seed: 1 });
  assert.deepEqual([out.nodes, out.links, out.hulls, out.ghosts], [[], [], [], []]);
});

// ── The release axis (T4): one column per release, a band per theme ──
const RELEASED = { A: ["v1", "v2"], B: ["unreleased", "none"] };
const byRelease = (cards: NetworkCard[]) => ({ columns: ["v1", "v2", "unreleased", "none"], of: Object.fromEntries(cards.map((c, i) => [c.id, [...RELEASED.A, ...RELEASED.B][i % 4]!])) });

test("the release axis puts the columns in the order given and each node in its column", () => {
  const cards = many(40);
  const axis = byRelease(cards);
  const { nodes, columns } = layoutNetwork(cards, [], themes(["A", "B", "C"]), { seed: 1, axis });
  assert.deepEqual(columns.map((c) => c.release), ["v1", "v2", "unreleased", "none"]);
  assert.deepEqual(columns.map((c) => c.count), [10, 10, 10, 10]);
  for (let i = 1; i < columns.length; i++) assert.ok(columns[i]!.x0 >= columns[i - 1]!.x1 - 0.001, "columns follow each other left to right");
  for (const n of nodes) {
    const col = columns.find((c) => c.release === axis.of[n.id])!;
    assert.ok(n.x >= col.x0 - 1 && n.x <= col.x1 + 1, `card ${n.id} in the column of ${col.release}`);
  }
});

test("a release no drawn card is in has no column, and without an axis there are none", () => {
  const cards = [card(1, "A"), card(2, "A")];
  const { columns } = layoutNetwork(cards, [], themes(["A"]), { axis: { columns: ["v1", "v2", "none"], of: { 1: "v2", 2: "v2" } } });
  assert.deepEqual(columns.map((c) => c.release), ["v2"]);
  assert.deepEqual(layoutNetwork(cards, [], themes(["A"])).columns, []);
});
