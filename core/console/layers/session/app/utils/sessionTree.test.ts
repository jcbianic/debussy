import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { PALETTES } from "../../../../app/utils/appearance.ts";
import { ROLE_HUES, roleHue, roleHues } from "../../../../app/utils/role.ts";
import { BESIDE_MIN, buildPairs, countsText, GEOMETRY, sequenceWidth, pairCounts, pairIndex, pairItems, pairView, partiesOf, sequence, treeHues, waitText, type Tree, type TreeMessage, type TreeNode } from "./sessionTree.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const T = (min: number, sec = 0) => `2026-11-08T10:${String(min).padStart(2, "0")}:${String(sec).padStart(2, "0")}Z`;
const node = (o: Partial<TreeNode> & { id: string; name: string }): TreeNode => ({
  label: o.name, title: "", role: "", status: "done", archived: false, owner: "director", owner_name: "director", depth: 0, started_at: T(0), ended_at: null, cost_usd: 0, tree_cost_usd: 0, runs: [], link: null, ...o,
});
const msg = (o: Partial<TreeMessage> & { id: number; sender: string; session: string; body: string; at: string }): TreeMessage => ({
  sender_name: o.sender, sender_run: null, run: 1, state: "delivered", delivered_at: o.at, link: null, ...o,
});

// lead (Director) -> impl-a -> rev; lead -> impl-b; a sister speaks, the Director speaks to lead, a stranger speaks to lead. The links
// are those the brick would make (core/domain/debussy/session/tree.py): the console does not make them again.
const tree: Tree = {
  root: "lead", focus: "rev", partial: false, counts: { sessions: 4, runs: 4, running: 1, cost_usd: 0 },
  sessions: [
    node({ id: "lead", name: "lead", role: "conductor", title: "Pilote", status: "running", runs: [{ n: 1, status: "running", started_at: T(0), ended_at: null, cost_usd: null, result: "" }] }),
    node({ id: "ia", name: "impl-a", role: "builder", title: "Partie A", owner: "lead", owner_name: "lead", depth: 1, link: 0, runs: [{ n: 1, status: "done", started_at: T(2), ended_at: T(10), cost_usd: 0.5, result: "A est faite\nplus bas" }] }),
    node({ id: "rev", name: "rev", role: "checker", owner: "ia", owner_name: "impl-a", depth: 2, link: 1 }),
    node({ id: "ib", name: "impl-b", role: "weird", owner: "lead", owner_name: "lead", depth: 1, link: 2, runs: [{ n: 1, status: "done", started_at: T(3), ended_at: T(4), cost_usd: 0, result: "" }] }),
  ],
  messages: [
    msg({ id: 1, sender: "director", sender_name: "director", session: "lead", body: "pilote", at: T(0), delivered_at: T(0) }),
    msg({ id: 2, sender: "lead", sender_name: "lead", sender_run: 1, session: "ia", body: "partie A\nligne 2", at: T(2), delivered_at: T(2), link: 0 }),
    msg({ id: 3, sender: "lead", sender_name: "lead", sender_run: 1, session: "ib", body: "partie B", at: T(3), delivered_at: T(6), run: 1, link: 2 }),
    msg({ id: 4, sender: "ib", sender_name: "impl-b", sender_run: 1, session: "ia", body: "une soeur", at: T(4), delivered_at: null, state: "pending", run: null }),
    msg({ id: 5, sender: "ia", sender_name: "impl-a", sender_run: 1, session: "lead", body: "A prête", at: T(9), delivered_at: null, state: "pending", run: null, link: 0 }),
    msg({ id: 6, sender: "x1", sender_name: "ailleurs-1", session: "lead", body: "coucou", at: T(11), delivered_at: T(11) }),
  ],
  links: [
    { owner: "lead", owner_name: "lead", session: "ia", steps: [{ at: T(2), message: 2, run: null }, { at: T(9), message: 5, run: null }, { at: T(10), message: null, run: 1 }], down: 1, up: 1, results: 1 },
    { owner: "ia", owner_name: "impl-a", session: "rev", steps: [], down: 0, up: 0, results: 0 },
    { owner: "lead", owner_name: "lead", session: "ib", steps: [{ at: T(3), message: 3, run: null }], down: 1, up: 0, results: 0 },
  ],
};

test("the pairs are the brick's links in their order, then what was said outside them, by parties", () => {
  const pairs = buildPairs(tree);
  assert.deepEqual(pairs.map((p) => `${p.kind}:${p.a}>${p.b}`), ["link:lead>ia", "link:ia>rev", "link:lead>ib", "director:director>lead", "side:ib>ia", "side:x1>lead"]);
  assert.equal(pairIndex(pairs, "ia", "lead"), 0, "either way round");
  assert.equal(pairIndex(pairs, "ia", "ib"), 4);
  assert.equal(pairIndex(pairs, "rev", "ib"), -1);
});

test("a link holds what the brick put in it, with its counts; a side exchange holds its messages and no result", () => {
  const pairs = buildPairs(tree);
  assert.deepEqual(pairItems(tree, pairs[0]!).map((i) => i.id), ["m2", "m5", "ia-r1"]);
  assert.deepEqual(pairCounts(tree, pairs[0]!), { down: 1, up: 1, res: 1 });
  assert.deepEqual(pairItems(tree, pairs[4]!).map((i) => i.id), ["m4"]);
  assert.deepEqual(pairItems(tree, pairs[2]!).map((i) => i.id), ["m3"], "an empty result is no result");
  assert.equal(countsText({ down: 1, up: 1, res: 2 }, FR_TONGUE), "↓1 ↑1 · 2 résultats");
  assert.equal(countsText({ down: 0, up: 3, res: 0 }, FR_TONGUE), "↓0 ↑3");
});

test("the console keeps the brick's order and counts, and never sorts a link again", () => {
  const t: Tree = { ...tree, links: [{ ...tree.links[0]!, steps: [...tree.links[0]!.steps].reverse(), down: 7 }, ...tree.links.slice(1)] };
  assert.deepEqual(pairItems(t, buildPairs(t)[0]!).map((i) => i.id), ["ia-r1", "m5", "m2"]);
  assert.equal(pairCounts(t, buildPairs(t)[0]!).down, 7);
});

test("the parties: the Director, the tree, and those who speak from outside, who keep their name", () => {
  const who = partiesOf(tree, FR_TONGUE);
  assert.deepEqual([...who.keys()], ["director", "lead", "ia", "rev", "ib", "x1"]);
  assert.equal(who.get("x1")?.name, "ailleurs-1");
  assert.equal(who.get("x1")?.inTree, false);
});

test("a role's colour is a slot its word always lands in, whatever the word: no role name is known", () => {
  const slots = Array.from({ length: ROLE_HUES }, (_, i) => String(i + 1));
  assert.equal(roleHue(""), "none");
  assert.equal(roleHue("builder"), roleHue("builder"), "the same word, the same colour");
  const words = Array.from({ length: 200 }, (_, i) => `role-${i}`).concat(["builder", "checker", "weird", "été", "director"]);
  for (const w of words) assert.ok(slots.includes(roleHue(w)), w);
  assert.deepEqual(new Set(words.map(roleHue)), new Set(slots), "the words spread over every slot");
});

test("the Director keeps its own colour; a session whose role is the word « director » does not take it", () => {
  const t: Tree = { ...tree, sessions: [node({ id: "s", name: "s", role: "director" }), node({ id: "n", name: "n" })], messages: [], links: [] };
  const l = sequence(t, buildPairs(t), "UTC", undefined, undefined, FR_TONGUE);
  assert.deepEqual(l.columns.map((c) => [c.role, c.hue]), [["", "director"], ["director", roleHue("director")], ["", "none"]]);
  assert.notEqual(roleHue("director"), "director");
});

test("two roles that hash to one slot get two colours, in the columns and in the panel, the first to come keeping its own", () => {
  const words = ["architect", "ux-designer", "product-owner", "developer", "lead", "reviewer", "tester", "writer", "planner", "analyst"];
  const [a, b] = words.flatMap((x) => words.filter((y) => x < y && roleHue(x) === roleHue(y)).map((y) => [x, y] as const))[0]!;
  const t: Tree = {
    ...tree, sessions: [node({ id: "s", name: "s", role: a }), node({ id: "n", name: "n", role: b, owner: "s", owner_name: "s", depth: 1, link: 0 })],
    messages: [msg({ id: 1, sender: "s", session: "n", body: "go", at: T(1), link: 0 }), msg({ id: 2, sender: "n", session: "s", body: "fait", at: T(2), link: 0 })],
    links: [{ owner: "s", owner_name: "s", session: "n", steps: [{ at: T(1), message: 1, run: null }, { at: T(2), message: 2, run: null }], down: 1, up: 1, results: 0 }],
  };
  const l = sequence(t, buildPairs(t), "UTC", undefined, undefined, FR_TONGUE);
  assert.deepEqual(l.columns.map((c) => c.hue), ["director", roleHue(a), roleHues([a, b]).get(b)]);
  assert.notEqual(l.columns[1]!.hue, l.columns[2]!.hue);
  assert.deepEqual(l.arrows.map((x) => x.hue), [l.columns[1]!.hue, l.columns[2]!.hue], "an arrow takes its sender's colour");
  assert.deepEqual(pairView(t, buildPairs(t), 0, "UTC", undefined, FR_TONGUE)!.items.map((i) => i.hue), [l.columns[1]!.hue, l.columns[2]!.hue], "and so does a line of the panel");
  assert.equal(treeHues(t, FR_TONGUE).get(b), l.columns[2]!.hue);
});

test("a session with no sub-session is a flat tree: the Director's column, its own, and the bar of its run", () => {
  const solo: Tree = { ...tree, sessions: [node({ id: "s", name: "s", runs: [{ n: 1, status: "done", started_at: T(0), ended_at: T(2), cost_usd: null, result: "" }] })], messages: [], links: [] };
  const l = sequence(solo, buildPairs(solo), "UTC", NOW, undefined, FR_TONGUE);
  assert.deepEqual(l.columns.map((c) => c.id), ["director", "s"]);
  assert.equal(l.arrows.length, 0);
  assert.equal(l.bars.length, 1);
});

test("every palette gives a colour to the Director, to no role and to each slot, in both modes", () => {
  const tokens = ["director", "none", ...Array.from({ length: ROLE_HUES }, (_, i) => String(i + 1))].map((t) => `--sk-role-${t}:`);
  for (const { id } of PALETTES) {
    const css = readFileSync(new URL(`../../../../app/assets/css/theme/palettes/${id}.css`, import.meta.url), "utf8");
    const modes = css.split(/^html/m).filter((b) => b.includes("{"));
    assert.equal(modes.length, 2, `${id}: a light and a dark mode`);
    for (const mode of modes) for (const t of tokens) assert.ok(mode.includes(t), `${id}: ${t}`);
    assert.doesNotMatch(css, /--sk-role-(?!director:|none:)[a-z]+:/, `${id}: no role is named`);
  }
});

test("waiting is said in minutes when it is long, and pending counts from now", () => {
  const m = tree.messages;
  assert.equal(waitText(m[1]!, "UTC", undefined, FR_TONGUE), "lu par r1");
  assert.equal(waitText(m[2]!, "UTC", undefined, FR_TONGUE), "lu 10:06 par r1 (+3 min)");
  assert.equal(waitText(m[3]!, "UTC", undefined, FR_TONGUE), "en attente");
  assert.equal(waitText(m[3]!, "UTC", Date.parse(T(7)), FR_TONGUE), "en attente · 3 min");
});

test("a time is read in the zone given", () => {
  const m = tree.messages;
  assert.equal(waitText(m[2]!, "Europe/Paris", undefined, FR_TONGUE), "lu 11:06 par r1 (+3 min)");
  assert.equal(pairView(tree, buildPairs(tree), 0, "Europe/Paris", Date.parse(T(12)), FR_TONGUE)!.items[0]!.time, "11:02");
  assert.ok(sequence(tree, buildPairs(tree), "Europe/Paris", NOW, undefined, FR_TONGUE).arrows.some((a) => a.time === "11:02"));
});

test("the view of a link says every message and result word for word, with who to whom and which runs", () => {
  const v = pairView(tree, buildPairs(tree), 0, "UTC", Date.parse(T(12)), FR_TONGUE)!;
  assert.equal(v.title, "lead ⇄ impl-a");
  assert.equal(v.what, "lien propriétaire → sous-session · « Partie A »");
  assert.equal(v.summary, "lien propriétaire → sous-session · « Partie A » · ↓1 ↑1 · 1 résultat");
  assert.deepEqual(v.items.map((i) => [i.dir, i.time, i.route]), [
    ["↓", "10:02", "lead · run 1 → impl-a · run 1"],
    ["↑", "10:09", "impl-a · run 1 → lead"],
    ["◇", "10:10", "résultat de impl-a · run 1"],
  ]);
  assert.equal(v.items[0]!.body, "partie A\nligne 2");
  assert.equal(v.items[1]!.wait, "en attente depuis 3 min");
  assert.equal(v.items[2]!.body, "A est faite\nplus bas");
  assert.equal(v.items[1]!.hue, treeHues(tree, FR_TONGUE).get("builder"));
  assert.equal(v.items[2]!.hue, treeHues(tree, FR_TONGUE).get("builder"), "a result takes the colour of the session that gives it");
  assert.equal(pairView(tree, buildPairs(tree), 99, "UTC", undefined, FR_TONGUE), null);
});

test("the view of a side exchange has plain arrows and no link wording", () => {
  const v = pairView(tree, buildPairs(tree), 4, "UTC", undefined, FR_TONGUE)!;
  assert.equal(v.what, "échange hors lien");
  assert.deepEqual(v.items.map((i) => i.dir), ["→"]);
  assert.equal(pairView(tree, buildPairs(tree), 3, "UTC", undefined, FR_TONGUE)!.what, "messages du Directeur");
});

const NOW = Date.parse(T(12));
test("the sequence: a column per party, the Director first, the outsiders last, one row per event in time order", () => {
  const l = sequence(tree, buildPairs(tree), "UTC", NOW, undefined, FR_TONGUE);
  const { colWidth, left, top, row } = GEOMETRY;
  assert.deepEqual(l.columns.map((c) => c.id), ["director", "lead", "ia", "rev", "ib", "x1"]);
  assert.deepEqual(l.columns.map((c) => c.x), l.columns.map((_, i) => left + i * colWidth + colWidth / 2));
  assert.deepEqual([l.columns[4]!.role, l.columns[4]!.hue], ["weird", treeHues(tree, FR_TONGUE).get("weird")], "any role word is shown, and coloured");
  assert.deepEqual([l.columns[0]!.hue, l.columns[5]!.hue], ["director", "none"], "the Director has its colour, an outsider none");
  assert.equal(l.width, left + 6 * colWidth + 10);
  assert.deepEqual(l.arrows.map((a) => a.id), ["m1", "m2", "m3", "m4", "m5", "ia-r1", "m6"]);
  assert.deepEqual(l.arrows.map((a) => a.y), l.arrows.map((_, i) => top + 20 + i * row));
  assert.equal(l.height, top + 20 + 6 * row + row + 10);
});

test("arrows point from the sender to the recipient, a result goes up to its owner, a sister exchange is marked", () => {
  const l = sequence(tree, buildPairs(tree), "UTC", NOW, undefined, FR_TONGUE);
  const by = (id: string) => l.arrows.find((a) => a.id === id)!;
  assert.ok(by("m2").x2 > by("m2").x1, "owner to the sub-session, to the right");
  assert.ok(by("m5").x2 < by("m5").x1, "sub-session to the owner, to the left");
  assert.deepEqual([by("ia-r1").from, by("ia-r1").to, by("ia-r1").kind], ["ia", "lead", "result"]);
  assert.equal(by("m4").side, true);
  assert.equal(by("m2").side, false);
  assert.equal(by("m2").pair, 0);
  assert.equal(by("m6").pair, 5);
});

test("a session drawn under another by a brick above sends its result to the session that carries it, not to its owner", () => {
  const grafted: Tree = {
    root: "lead", focus: "lead", partial: false, counts: { sessions: 2, runs: 2, running: 0, cost_usd: 0 },
    sessions: [
      node({ id: "lead", name: "lead", runs: [{ n: 1, status: "done", started_at: T(0), ended_at: T(9), cost_usd: 0, result: "" }] }),
      node({ id: "dg", name: "relecture", owner: "assignment:7", owner_name: "assignment:7", depth: 1, link: 0, runs: [{ n: 1, status: "done", started_at: T(2), ended_at: T(8), cost_usd: 0, result: "relu" }] }),
    ],
    messages: [msg({ id: 1, sender: "lead", sender_name: "lead", session: "dg", body: "relis", at: T(2), link: 0 })],
    links: [{ owner: "lead", owner_name: "lead", session: "dg", steps: [{ at: T(2), message: 1, run: null }, { at: T(8), message: null, run: 1 }], down: 1, up: 0, results: 1 }],
  };
  const l = sequence(grafted, buildPairs(grafted), "UTC", NOW, undefined, FR_TONGUE);
  const result = l.arrows.find((a) => a.kind === "result")!;
  assert.deepEqual([result.from, result.to], ["dg", "lead"]);
  assert.ok(result.x2 < result.x1, "up to the session that carries it");
  assert.deepEqual(l.columns.map((c) => c.id), ["director", "lead", "dg"], "no column for its owner, nor « hors de l'arbre »");
  assert.ok(!partiesOf(grafted, FR_TONGUE).has("assignment:7"));
});

test("labels carry the first line of the message, the result is prefixed, the sub-label says the runs and the wait", () => {
  const l = sequence(tree, buildPairs(tree), "UTC", NOW, undefined, FR_TONGUE);
  const by = (id: string) => l.arrows.find((a) => a.id === id)!;
  assert.equal(by("m2").label, "partie A");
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
  const t: Tree = { ...tree, messages: [msg({ id: 1, sender: "lead", session: "ia", body: long, at: T(2) })] };
  const a = sequence(t, buildPairs(t), "UTC", NOW, undefined, FR_TONGUE).arrows[0]!;
  assert.ok(a.label.endsWith("…") && a.label.length < 30);
});

test("run bars sit on their column between the rows by interpolation; a live run is open down to the bottom", () => {
  const l = sequence(tree, buildPairs(tree), "UTC", NOW, undefined, FR_TONGUE);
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
  const lead = l.bars.find((b) => b.session === "lead")!;
  assert.equal(lead.open, true);
  assert.equal(lead.y2, l.height - 6);
  assert.equal(lead.x, l.columns[1]!.x);
});

test("between two rows a time is placed in proportion", () => {
  const t: Tree = {
    ...tree,
    sessions: [node({ id: "lead", name: "lead", runs: [{ n: 1, status: "done", started_at: T(0, 0), ended_at: T(0, 30), cost_usd: 0, result: "" }] }), tree.sessions[1]!],
    messages: [msg({ id: 1, sender: "director", session: "lead", body: "a", at: T(0) }), msg({ id: 2, sender: "director", session: "lead", body: "b", at: T(1) })],
    links: [{ owner: "lead", owner_name: "lead", session: "ia", steps: [], down: 0, up: 0, results: 0 }],
  };
  const l = sequence(t, buildPairs(t), "UTC", NOW, undefined, FR_TONGUE);
  const [a, b] = [l.arrows[0]!.y, l.arrows[1]!.y];
  assert.equal(l.bars[0]!.y2, a + (b - a) / 2);
});

test("a tree with no event still has a layout", () => {
  const t: Tree = { root: "s", focus: "s", partial: false, counts: { sessions: 1, runs: 1, running: 1, cost_usd: 0 }, messages: [], links: [], sessions: [node({ id: "s", name: "s", runs: [{ n: 1, status: "running", started_at: T(0), ended_at: null, cost_usd: null, result: "" }] })] };
  const l = sequence(t, buildPairs(t), "UTC", undefined, undefined, FR_TONGUE);
  assert.equal(l.arrows.length, 0);
  assert.equal(l.columns.length, 2);
  assert.ok(l.height > GEOMETRY.top);
});

test("the columns tighten to fit the width they are given, down to a floor, then the diagram scrolls", () => {
  const { colWidth, minColWidth, left } = GEOMETRY;
  const wide = sequence(tree, buildPairs(tree), "UTC", NOW, 2000, FR_TONGUE);
  assert.equal(wide.colWidth, colWidth);   // room to spare: the full width, never wider
  const fit = sequence(tree, buildPairs(tree), "UTC", NOW, 900, FR_TONGUE);
  assert.ok(fit.colWidth < colWidth && fit.width <= 900, "six columns tighten to hold in 900 px");
  assert.equal(fit.colWidth, Math.floor((900 - left - 10) / 6));
  const tight = sequence(tree, buildPairs(tree), "UTC", NOW, 300, FR_TONGUE);
  assert.equal(tight.colWidth, minColWidth);   // no narrower than the floor: beyond it, it scrolls
  assert.ok(tight.width > 300);
  assert.ok(fit.columns.every((c) => c.head.length <= Math.floor((fit.colWidth - 24) / 6.4)), "a title is cut to its column");
});

test("a run's label sits left of its bar, where the arrows' labels never start", () => {
  const l = sequence(tree, buildPairs(tree), "UTC", NOW, undefined, FR_TONGUE);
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

test("a session's column says its own cost, and the cost of what is below it only when that is more", () => {
  const t: Tree = { ...tree, sessions: [node({ id: "p", name: "p", cost_usd: 0.25, tree_cost_usd: 0.75 }), node({ id: "q", name: "q", cost_usd: 0.5, tree_cost_usd: 0.5 })], messages: [], links: [] };
  const l = sequence(t, buildPairs(t), "UTC", undefined, undefined, FR_TONGUE);
  assert.deepEqual(l.columns.map((c) => c.cost), ["", "$0.25 · sous-arbre $0.75", "$0.50"]);
});

test("a session of the tree is drawn by its label, its name staying its address", () => {
  const labelled: Tree = { ...tree, sessions: [node({ id: "a", name: "stage-x-landing", label: "Verdi · steward d'étape landing · Debussy" })], messages: [], links: [] };
  const party = partiesOf(labelled, FR_TONGUE).get("a")!;
  assert.equal(party.name, "Verdi · steward d'étape landing · Debussy");
  assert.equal(party.id, "a");
  const column = sequence(labelled, buildPairs(labelled), "UTC", undefined, undefined, FR_TONGUE).columns.find((c) => c.id === "a")!;
  assert.equal(column.full, "Verdi · steward d'étape landing · Debussy");
});

test("a named Director is the one Director of the tree: their column, their pair and their colour, never an outsider's (ADR 0102)", () => {
  const named: Tree = { ...tree, messages: tree.messages.map((m) => (m.id === 1 ? { ...m, sender: "director:jc", sender_name: "jc" } : m)) };
  assert.deepEqual(buildPairs(named).map((p) => `${p.kind}:${p.a}>${p.b}`), buildPairs(tree).map((p) => `${p.kind}:${p.a}>${p.b}`));
  const layout = sequence(named, buildPairs(named), "UTC", undefined, undefined, FR_TONGUE);
  assert.deepEqual(layout.columns.map((c) => c.id), ["director", "lead", "ia", "rev", "ib", "x1"]);
  assert.equal(layout.arrows[0]!.from, "director");
  assert.equal(layout.arrows[0]!.hue, "director");
  assert.equal(partiesOf(named, FR_TONGUE).has("director:jc"), false);
});
