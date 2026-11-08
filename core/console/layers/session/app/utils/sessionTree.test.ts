import { test } from "node:test";
import assert from "node:assert/strict";
import { BESIDE_MIN, buildPairs, countsText, GEOMETRY, sequenceWidth, hm, pairCounts, pairIndex, pairItems, pairView, partiesOf, roleKey, sequence, waitText, type Tree, type TreeMessage, type TreeNode } from "./sessionTree.ts";

const T = (min: number, sec = 0) => `2026-11-08T10:${String(min).padStart(2, "0")}:${String(sec).padStart(2, "0")}Z`;
const node = (o: Partial<TreeNode> & { id: string; name: string }): TreeNode => ({
  title: "", role: "", status: "done", archived: false, owner: "director", owner_name: "director", depth: 0, started_at: T(0), ended_at: null, cost_usd: 0, runs: [], ...o,
});
const msg = (o: Partial<TreeMessage> & { id: number; sender: string; session: string; body: string; at: string }): TreeMessage => ({
  sender_name: o.sender, sender_run: null, run: 1, state: "delivered", delivered_at: o.at, ...o,
});

// card (Directeur) -> impl-a -> rev ; card -> impl-b ; une sœur parle, le Directeur parle à rev, un inconnu parle à card.
const tree: Tree = {
  root: "card", focus: "rev", partial: false,
  sessions: [
    node({ id: "card", name: "card", role: "orchestrator", title: "Orchestre", status: "running", runs: [{ n: 1, status: "running", started_at: T(0), ended_at: null, cost_usd: null, result: "" }] }),
    node({ id: "ia", name: "impl-a", role: "implementer", title: "Tranche A", owner: "card", owner_name: "card", depth: 1, runs: [{ n: 1, status: "done", started_at: T(2), ended_at: T(10), cost_usd: 0.5, result: "A est faite\nplus bas" }] }),
    node({ id: "rev", name: "rev", role: "reviewer", owner: "ia", owner_name: "impl-a", depth: 2 }),
    node({ id: "ib", name: "impl-b", role: "weird", owner: "card", owner_name: "card", depth: 1, runs: [{ n: 1, status: "done", started_at: T(3), ended_at: T(4), cost_usd: 0, result: "" }] }),
  ],
  messages: [
    msg({ id: 1, sender: "director", sender_name: "director", session: "card", body: "orchestre", at: T(0), delivered_at: T(0) }),
    msg({ id: 2, sender: "card", sender_name: "card", sender_run: 1, session: "ia", body: "tranche A\nligne 2", at: T(2), delivered_at: T(2) }),
    msg({ id: 3, sender: "card", sender_name: "card", sender_run: 1, session: "ib", body: "tranche B", at: T(3), delivered_at: T(6), run: 1 }),
    msg({ id: 4, sender: "ib", sender_name: "impl-b", sender_run: 1, session: "ia", body: "une soeur", at: T(4), delivered_at: null, state: "pending", run: null }),
    msg({ id: 5, sender: "ia", sender_name: "impl-a", sender_run: 1, session: "card", body: "A prête", at: T(9), delivered_at: null, state: "pending", run: null }),
    msg({ id: 6, sender: "x1", sender_name: "ailleurs-1", session: "card", body: "coucou", at: T(11), delivered_at: T(11) }),
  ],
};

test("the pairs are the links in tree order, then the Director's and the sisters' exchanges", () => {
  const pairs = buildPairs(tree);
  assert.deepEqual(pairs.map((p) => `${p.kind}:${p.a}>${p.b}`), ["link:card>ia", "link:ia>rev", "link:card>ib", "director:director>card", "side:ib>ia", "side:x1>card"]);
  assert.equal(pairIndex(pairs, "ia", "card"), 0, "either way round");
  assert.equal(pairIndex(pairs, "ia", "ib"), 4);
  assert.equal(pairIndex(pairs, "rev", "ib"), -1);
});

test("a link holds the messages both ways and the child's results, in time order; a side exchange holds no result", () => {
  const pairs = buildPairs(tree);
  assert.deepEqual(pairItems(tree, pairs[0]!).map((i) => i.id), ["m2", "m5", "ia-r1"]);
  assert.deepEqual(pairCounts(tree, pairs[0]!), { down: 1, up: 1, res: 1 });
  assert.deepEqual(pairItems(tree, pairs[4]!).map((i) => i.id), ["m4"]);
  assert.deepEqual(pairItems(tree, pairs[2]!).map((i) => i.id), ["m3"], "an empty result is no result");
  assert.equal(countsText({ down: 1, up: 1, res: 2 }), "↓1 ↑1 · 2 résultats");
  assert.equal(countsText({ down: 0, up: 3, res: 0 }), "↓0 ↑3");
});

test("a result and a message at the same instant: the message first", () => {
  const t: Tree = { ...tree, messages: [msg({ id: 9, sender: "ia", session: "card", body: "m", at: T(10) })] };
  assert.deepEqual(pairItems(t, buildPairs(t)[0]!).map((i) => i.kind), ["msg", "result"]);
});

test("the parties: the Director, the tree, and those who speak from outside, who keep their name", () => {
  const who = partiesOf(tree);
  assert.deepEqual([...who.keys()], ["director", "card", "ia", "rev", "ib", "x1"]);
  assert.equal(who.get("x1")?.name, "ailleurs-1");
  assert.equal(who.get("x1")?.inTree, false);
  assert.equal(roleKey("implementer"), "implementer");
  assert.equal(roleKey("weird"), "other");
  assert.equal(roleKey(""), "other");
});

test("waiting is said in minutes when it is long, and pending counts from now", () => {
  const m = tree.messages;
  assert.equal(waitText(m[1]!), "lu par r1");
  assert.equal(waitText(m[2]!), "lu 10:06 par r1 (+3 min)");
  assert.equal(waitText(m[3]!), "en attente");
  assert.equal(waitText(m[3]!, Date.parse(T(7))), "en attente · 3 min");
  assert.equal(hm(T(5, 9)), "10:05");
  assert.equal(hm(""), "—");
});

test("the view of a link says every message and result word for word, with who to whom and which runs", () => {
  const v = pairView(tree, buildPairs(tree), 0, Date.parse(T(12)))!;
  assert.equal(v.title, "card ⇄ impl-a");
  assert.equal(v.what, "lien propriétaire → sous-session · « Tranche A »");
  assert.equal(v.summary, "lien propriétaire → sous-session · « Tranche A » · ↓1 ↑1 · 1 résultat");
  assert.deepEqual(v.items.map((i) => [i.dir, i.time, i.route]), [
    ["↓", "10:02", "card · run 1 → impl-a · run 1"],
    ["↑", "10:09", "impl-a · run 1 → card"],
    ["◇", "10:10", "résultat de impl-a · run 1"],
  ]);
  assert.equal(v.items[0]!.body, "tranche A\nligne 2");
  assert.equal(v.items[1]!.wait, "en attente depuis 3 min");
  assert.equal(v.items[2]!.body, "A est faite\nplus bas");
  assert.equal(v.items[1]!.role, "implementer");
  assert.equal(pairView(tree, buildPairs(tree), 99), null);
});

test("the view of a side exchange has plain arrows and no link wording", () => {
  const v = pairView(tree, buildPairs(tree), 4)!;
  assert.equal(v.what, "échange hors lien");
  assert.deepEqual(v.items.map((i) => i.dir), ["→"]);
  assert.equal(pairView(tree, buildPairs(tree), 3)!.what, "messages du Directeur");
});

const NOW = Date.parse(T(12));
test("the sequence: a column per party, the Director first, the outsiders last, one row per event in time order", () => {
  const l = sequence(tree, buildPairs(tree), NOW);
  const { colWidth, left, top, row } = GEOMETRY;
  assert.deepEqual(l.columns.map((c) => c.id), ["director", "card", "ia", "rev", "ib", "x1"]);
  assert.deepEqual(l.columns.map((c) => c.x), l.columns.map((_, i) => left + i * colWidth + colWidth / 2));
  assert.equal(l.columns[4]!.role, "other");
  assert.equal(l.width, left + 6 * colWidth + 10);
  assert.deepEqual(l.arrows.map((a) => a.id), ["m1", "m2", "m3", "m4", "m5", "ia-r1", "m6"]);
  assert.deepEqual(l.arrows.map((a) => a.y), l.arrows.map((_, i) => top + 20 + i * row));
  assert.equal(l.height, top + 20 + 6 * row + row + 10);
});

test("arrows point from the sender to the recipient, a result goes up to its owner, a sister exchange is marked", () => {
  const l = sequence(tree, buildPairs(tree), NOW);
  const by = (id: string) => l.arrows.find((a) => a.id === id)!;
  assert.ok(by("m2").x2 > by("m2").x1, "owner to the sub-session, to the right");
  assert.ok(by("m5").x2 < by("m5").x1, "sub-session to the owner, to the left");
  assert.deepEqual([by("ia-r1").from, by("ia-r1").to, by("ia-r1").kind], ["ia", "card", "result"]);
  assert.equal(by("m4").side, true);
  assert.equal(by("m2").side, false);
  assert.equal(by("m2").pair, 0);
  assert.equal(by("m6").pair, 5);
});

test("labels carry the first line of the message, the result is prefixed, the sub-label says the runs and the wait", () => {
  const l = sequence(tree, buildPairs(tree), NOW);
  const by = (id: string) => l.arrows.find((a) => a.id === id)!;
  assert.equal(by("m2").label, "tranche A");
  assert.equal(by("m2").sub, "r1 → lu par r1");
  assert.equal(by("m3").sub, "r1 → lu 10:06 par r1 (+3 min)");
  assert.equal(by("m5").sub, "r1 → en attente · 3 min");
  assert.equal(by("m1").sub, "lu par r1");
  assert.match(by("ia-r1").label, /^résultat r1 : A est/);   // prefixed, cut short of the run label at its arrival
  assert.equal(by("ia-r1").sub, "");
  assert.equal(by("m2").time, "10:02");
});

test("a label too long for its arrow is cut with an ellipsis", () => {
  const long = "x".repeat(300);
  const t: Tree = { ...tree, messages: [msg({ id: 1, sender: "card", session: "ia", body: long, at: T(2) })] };
  const a = sequence(t, buildPairs(t), NOW).arrows[0]!;
  assert.ok(a.label.endsWith("…") && a.label.length < 30);
});

test("run bars sit on their column between the rows by interpolation; a live run is open down to the bottom", () => {
  const l = sequence(tree, buildPairs(tree), NOW);
  const ys = new Map(l.arrows.map((a) => [a.id, a.y]));
  const ia = l.bars.find((b) => b.session === "ia")!;
  assert.equal(ia.y1, ys.get("m2"));          // started at the time of m2
  assert.equal(ia.y2, ys.get("ia-r1"));       // ended at the time of its result
  assert.equal(ia.open, false);
  assert.equal(ia.label, "r1");
  const ib = l.bars.find((b) => b.session === "ib")!;
  const [m3, m4] = [ys.get("m3")!, ys.get("m4")!];
  assert.equal(ib.y1, m3);
  assert.equal(ib.y2, m4);                    // one minute after m3, exactly when m4 is said
  const card = l.bars.find((b) => b.session === "card")!;
  assert.equal(card.open, true);
  assert.equal(card.y2, l.height - 6);
  assert.equal(card.x, l.columns[1]!.x);
});

test("between two rows a time is placed in proportion", () => {
  const t: Tree = {
    ...tree,
    sessions: [node({ id: "card", name: "card", runs: [{ n: 1, status: "done", started_at: T(0, 0), ended_at: T(0, 30), cost_usd: 0, result: "" }] }), tree.sessions[1]!],
    messages: [msg({ id: 1, sender: "director", session: "card", body: "a", at: T(0) }), msg({ id: 2, sender: "director", session: "card", body: "b", at: T(1) })],
  };
  const l = sequence(t, buildPairs(t), NOW);
  const [a, b] = [l.arrows[0]!.y, l.arrows[1]!.y];
  assert.equal(l.bars[0]!.y2, a + (b - a) / 2);
});

test("a tree with no event still has a layout", () => {
  const t: Tree = { root: "s", focus: "s", partial: false, messages: [], sessions: [node({ id: "s", name: "s", runs: [{ n: 1, status: "running", started_at: T(0), ended_at: null, cost_usd: null, result: "" }] })] };
  const l = sequence(t, buildPairs(t));
  assert.equal(l.arrows.length, 0);
  assert.equal(l.columns.length, 2);
  assert.ok(l.height > GEOMETRY.top);
});

test("the columns tighten to fit the width they are given, down to a floor, then the diagram scrolls", () => {
  const { colWidth, minColWidth, left } = GEOMETRY;
  const wide = sequence(tree, buildPairs(tree), NOW, 2000);
  assert.equal(wide.colWidth, colWidth);   // room to spare: the full width, never wider
  const fit = sequence(tree, buildPairs(tree), NOW, 900);
  assert.ok(fit.colWidth < colWidth && fit.width <= 900, "six columns tighten to hold in 900 px");
  assert.equal(fit.colWidth, Math.floor((900 - left - 10) / 6));
  const tight = sequence(tree, buildPairs(tree), NOW, 300);
  assert.equal(tight.colWidth, minColWidth);   // no narrower than the floor: beyond it, it scrolls
  assert.ok(tight.width > 300);
  assert.ok(fit.columns.every((c) => c.head.length <= Math.floor((fit.colWidth - 24) / 6.4)), "a title is cut to its column");
});

test("a run's label sits left of its bar, where the arrows' labels never start", () => {
  const l = sequence(tree, buildPairs(tree), NOW);
  for (const b of l.bars) assert.ok(b.labelX < b.x - 6, `r${b.n} of ${b.session}`);
  for (const a of l.arrows) {
    const start = Math.min(a.x1, a.x2) + 4;   // where its label and sub-label begin: just right of the left end's bar
    for (const b of l.bars) if (Math.abs(b.x - start) < 20) assert.ok(start > b.labelX + 8, "the left end's run label is on the other side of its bar");
  }
});

test("the panel is beside the diagram only when the tree is wide enough; the diagram has what the panel leaves", () => {
  assert.equal(sequenceWidth(0), 0);
  assert.equal(sequenceWidth(BESIDE_MIN - 1), BESIDE_MIN - 1);
  assert.equal(sequenceWidth(1400), 1400 - 396);
});
