import { test } from "node:test";
import assert from "node:assert/strict";
import { relationsFixture } from "../../../../test/relations.ts";
import { roleHue } from "../../../../app/utils/role.ts";
import { cardExchangeView, cardLecture, cardPartyMark, cardPartyState, cardRelationsAround, cardRelationsLayout, cardRelationsLabel, cardRelationsStep } from "./cardRelations.ts";

const { T, party, exchange, message, card, DIRECTOR } = relationsFixture;

const overlap = (nodes: { x: number; y: number; r: number }[]) => nodes.some((a, i) => nodes.slice(i + 1).some((b) => Math.hypot(a.x - b.x, a.y - b.y) < a.r + b.r));

test("around the handler: the Director on top, the delegations on the right in the order of their first exchange, as the reading gave it", () => {
  const around = cardRelationsAround(card(3), "assignment:1");
  assert.equal(around.top?.key, "director");
  assert.deepEqual(around.right.map((p) => p.key), ["assignment:2", "assignment:3", "assignment:4"]);
  const r = card(3);
  r.exchanges.reverse();   // the order is the reading's: nothing is sorted here
  assert.deepEqual(cardRelationsAround(r, "assignment:1").right.map((p) => p.key), ["assignment:4", "assignment:3", "assignment:2"]);
});

test("the parties outside the card (the engine, another session) are not drawn", () => {
  const r = card(1);
  r.parties.push(party("engine:x", { kind: "other", depth: 0 }) as never);
  r.exchanges.push(exchange("engine:x", "assignment:1", ["m9"]) as never);
  assert.deepEqual(cardRelationsAround(r, "assignment:1").right.map((p) => p.key), ["assignment:2"]);
});

test("the Director is at 12 o'clock, the centre in the middle, and one delegation sits at 1 o'clock", () => {
  const l = cardRelationsLayout(card(1), "assignment:1", 1200);
  const top = l.nodes.find((n) => n.key === "director")!;
  assert.equal(Math.round(top.x), 0);
  assert.equal(Math.round(top.y), -262);
  assert.deepEqual([l.nodes[0]!.key, l.nodes[0]!.x, l.nodes[0]!.y], ["assignment:1", 0, 0]);
  const one = l.nodes.find((n) => n.key === "assignment:2")!;
  assert.equal(Math.round((Math.atan2(one.y, one.x) * 180) / Math.PI), -60);
});

test("up to 6 delegations the step is 30°, then the arc tightens until the last one is at 6 o'clock, without overlap, at 7 and at 20", () => {
  const steps = [1, 2, 5, 6, 7, 20].map((n) => cardRelationsLayout(card(n), "assignment:1", 1200).step);
  assert.deepEqual(steps.slice(0, 4), [0, 30, 30, 30]);
  assert.ok(steps[4]! < 30 && steps[4]! > steps[5]!, "the step shrinks as they come");
  for (const n of [6, 7, 20]) {
    const l = cardRelationsLayout(card(n), "assignment:1", 1200);
    const right = l.nodes.filter((p) => p.slot === "right");
    assert.equal(right.length, n);
    assert.equal(Math.round(right.at(-1)!.y), 262, "the last one, at 6 o'clock");
    assert.equal(overlap(l.nodes), false, `${n} delegations`);
  }
});

test("a bubble's area follows its cost, and shrinks when the chord runs short", () => {
  const few = cardRelationsLayout(card(2), "assignment:1", 1200).nodes.filter((n) => n.slot === "right");
  assert.ok(few[1]!.r > few[0]!.r, "the dearer one is the bigger");
  const crowd = cardRelationsLayout(card(20), "assignment:1", 1200).nodes.filter((n) => n.slot === "right");
  assert.ok(crowd.at(-1)!.r < few[1]!.r, "the bubbles shrink with the room");
});

test("a label is on 3 lines beside the bubble, then under it past 4 o'clock on 2 lines, and on fewer as the arc tightens", () => {
  const places = (n: number) => cardRelationsLayout(card(n), "assignment:1", 1200).nodes.filter((p) => p.slot === "right").map((p) => `${p.label.side}${p.label.lines}`);
  assert.deepEqual(places(6), ["right3", "right3", "right3", "right3", "below2", "below2"]);
  const crowd = places(20);
  assert.equal(crowd[0], "right1");
  assert.equal(crowd.at(-1), "below0", "at 20 the names are in the tooltip");
});

test("a line's width follows the volume of the exchange; the line to a running agent is dashed, still", () => {
  const r = card(2);
  r.exchanges[1] = exchange("assignment:1", "assignment:2", ["m1", "m1", "m1", "m1"], 3, 1) as never;
  r.parties[2]!.states = [{ at: T(0), state: "running" }] as never;
  const edges = cardRelationsLayout(r, "assignment:1", 1200).edges;
  const w = (k: string) => edges.find((e) => e.key === k)!;
  assert.ok(w("assignment:2").width > w("assignment:3").width, "four messages weigh more than one");
  assert.equal(w("assignment:2").live, true);
  assert.equal(w("assignment:3").live, false);
});

test("a party's state is the last step of its function; the Director has none", () => {
  assert.equal(cardPartyState(party("a", { states: [{ at: T(0), state: "idle" }, { at: T(5), state: "running" }] }) as never), "running");
  assert.equal(cardPartyState(DIRECTOR as never), "");
});

test("a label tells the name, the role and persona, then the span of its runs, its exchange and its cost", () => {
  const r = card(1);
  const d = r.parties[2]!;
  Object.assign(d, { persona: "Farrenc", runs: [{ session: "s", n: 1, status: "done", started_at: T(3), ended_at: T(9) }] });
  assert.deepEqual(cardRelationsLabel(r, "assignment:1", d.key, "UTC"), ["d1", "Farrenc", "10:03–10:09 · ↓1 ↑0 · $1.00"]);
  assert.deepEqual([{ state: "running" }, { state: "idle" }, { state: "done" }].map((s) => cardPartyMark({ ...d, states: [s] } as never)), ["● actif", "en pause", ""]);
});

test("the exchange of the centre with a delegation, word for word: ↓ the order, ↑ the report, the brief apart", () => {
  const r = card(1);
  r.messages.push(message("m5", "assignment:2", "assignment:1", { at: T(8), text: "done", run: 2, delivered_at: null }) as never, message("m6", "assignment:1", "assignment:2", { preamble: "You are d1", text: "do it" }) as never);
  r.exchanges[1] = exchange("assignment:1", "assignment:2", ["m6", "m5"], 1, 1) as never;
  const view = cardExchangeView(r, "assignment:1", "assignment:2", "UTC")!;
  assert.equal(view.title, "card-42 ⇄ d1");
  assert.deepEqual([view.index, view.total], [1, 2], "the second of the centre's exchanges: the Director's, then this one");
  assert.deepEqual(view.items.map((i) => [i.dir, i.body]), [["↓", "do it"], ["↑", "done"]]);
  assert.deepEqual(view.items[0]!.brief, { label: "brief de naissance", text: "You are d1" });
  assert.equal(view.items[1]!.brief, undefined);
  assert.match(view.items[1]!.wait, /en attente/);
  assert.match(view.summary, /délégation · ↓1 ↑1 · entré n° 1/);
});

test("the Director's exchange: his messages down, the card's journal lines up, the journal named as the place they are written", () => {
  const r = card(1);
  r.messages.push(message("j3", "assignment:1", "director", { kind: "journal", label: "Rapport", text: "built" }) as never);
  r.exchanges[0] = exchange("director", "assignment:1", ["m0", "j3"], 1, 1) as never;
  const view = cardExchangeView(r, "assignment:1", "director", "UTC")!;
  assert.deepEqual(view.items.map((i) => [i.dir, i.kind, i.hue]), [["↓", "msg", "director"], ["↑", "journal", roleHue("card-handler")]]);
  assert.match(view.items[1]!.route, /journal · Rapport/);
  assert.equal(view.kind, "director");
});

test("no exchange, no view", () => {
  assert.equal(cardExchangeView(card(1), "assignment:1", "assignment:1", "UTC"), null);
  assert.equal(cardExchangeView(card(1), "assignment:1", "nobody", "UTC"), null);
});

test("◀ ▶ go round the centre's exchanges: the one on top, then those on the right", () => {
  const r = card(2);
  assert.equal(cardRelationsStep(r, "assignment:1", "director", 1), "assignment:2");
  assert.equal(cardRelationsStep(r, "assignment:1", "assignment:3", 1), "director", "turning round");
  assert.equal(cardRelationsStep(r, "assignment:1", "director", -1), "assignment:3");
});

test("the view of the talk tab is the one the address asks for, else the conversation", () => {
  assert.equal(cardLecture("relations"), "relations");
  assert.equal(cardLecture("tree"), "tree");
  assert.equal(cardLecture(undefined), "chat");
  assert.equal(cardLecture("ailleurs"), "chat");
  assert.equal(cardLecture(["relations"]), "chat");
});
