import { test } from "node:test";
import assert from "node:assert/strict";
import { relationsFixture } from "../../../../test/relations.ts";
import { roleHue } from "../../../../app/utils/role.ts";
import { cardInstrumentRows, cardInstrumentsEmpty, cardInstrumentsSummary, cardRelationsTray, cardExchangeView, cardLecture, cardPartyMark, cardPartyPersona, cardPartyState, cardRelationsAround, cardRelationsCentre, cardMissionsRunning, cardPartyBadge, cardAlsoNote, cardRelationsLabel, cardRelationsLayout, cardRelationsLegend, cardRelationsNote, cardRelationsStep, cardRelationsTrail, cardRelationsUp, cardActivations, cardExchangeCounts, cardFrieze, cardGlideStep, cardInstrumentsAt, cardRelationsAt, cardHues, cardPairKey, cardPickedOf, cardOffHandler, cardPartyCost, cardPartyPost, cardRelationsAria, cardDeposits, cardArtifactRows, cardArtifactsSummary, cardPartySession } from "./cardRelations.ts";
import type { CardInstrumentRow, CardRelationsRead, CardRelationsRing, CardRingKind } from "./cardRelations.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const { deposit, artifact, mission, T, party, exchange, message, card, instruments, servers, staircase, stewarded, DIRECTOR } = relationsFixture;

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
  assert.deepEqual(cardRelationsLabel(r, "assignment:1", d.key, "UTC", FR_TONGUE), ["d1", "Farrenc", "10:03–10:09 · ↓1 ↑0 · $1.00"]);
  assert.deepEqual([{ state: "running" }, { state: "idle" }, { state: "done" }].map((s) => cardPartyMark({ ...d, states: [s] } as never, FR_TONGUE)), ["● actif", "en pause", ""]);
});

test("a label that already begins with its agent does not say the persona again", () => {
  const r = card(1);
  const d = r.parties[2]!;
  Object.assign(d, { name: "Farrenc · carte 1 · Titre", persona: "Farrenc" });
  assert.equal(cardPartyPersona(d), "");
  assert.deepEqual(cardRelationsLabel(r, d.key, d.key, "UTC", FR_TONGUE).slice(0, 1), ["Farrenc · carte 1 · Titre"]);
  assert.equal(cardPartyPersona({ ...d, name: "d1" }), "Farrenc", "a name that does not say it keeps the persona beside it");
});

test("the exchange of the centre with a delegation, word for word: ↓ the order, ↑ the report, the brief apart", () => {
  const r = card(1);
  r.messages.push(message("m5", "assignment:2", "assignment:1", { at: T(8), text: "done", run: 2, delivered_at: null }) as never, message("m6", "assignment:1", "assignment:2", { preamble: "You are d1", text: "do it" }) as never);
  r.exchanges[1] = exchange("assignment:1", "assignment:2", ["m6", "m5"], 1, 1) as never;
  const view = cardExchangeView(r, "assignment:1", "assignment:2", "UTC", undefined, FR_TONGUE)!;
  assert.equal(view.title, "card-42 ⇄ d1");
  assert.deepEqual([view.index, view.total], [1, 2], "the second of the centre's exchanges: the Director's, then this one");
  assert.deepEqual(view.items.map((i) => [i.dir, i.body]), [["↓", "do it"], ["↑", "done"]]);
  assert.deepEqual(view.items[0]!.brief, { label: "brief de naissance", text: "You are d1" });
  assert.equal(view.items[1]!.brief, undefined);
  assert.match(view.items[1]!.wait, /en attente/);
  assert.match(view.summary, /délégation · ↓1 ↑1 · entré n° 1/);
});

test("a message reduced to its brief keeps the brief and carries an empty body, which the panel does not draw", () => {
  const r = card(1);
  r.messages.push(message("m6", "assignment:1", "assignment:2", { preamble: "You are d1", text: "" }) as never);
  r.exchanges[1] = exchange("assignment:1", "assignment:2", ["m6"], 1, 0) as never;
  const view = cardExchangeView(r, "assignment:1", "assignment:2", "UTC", undefined, FR_TONGUE)!;
  assert.deepEqual([view.items[0]!.body, view.items[0]!.brief?.text], ["", "You are d1"]);
});

test("the Director's exchange: his messages down, the card's journal lines up, the journal named as the place they are written", () => {
  const r = card(1);
  r.messages.push(message("j3", "assignment:1", "director", { kind: "journal", label: "Rapport", text: "built" }) as never);
  r.exchanges[0] = exchange("director", "assignment:1", ["m0", "j3"], 1, 1) as never;
  const view = cardExchangeView(r, "assignment:1", "director", "UTC", undefined, FR_TONGUE)!;
  assert.deepEqual(view.items.map((i) => [i.dir, i.kind, i.hue]), [["↓", "msg", "director"], ["↑", "journal", roleHue("card-handler")]]);
  assert.match(view.items[1]!.route, /journal · Rapport/);
  assert.equal(view.kind, "director");
});

test("no exchange, no view", () => {
  assert.equal(cardExchangeView(card(1), "assignment:1", "assignment:1", "UTC", undefined, FR_TONGUE), null);
  assert.equal(cardExchangeView(card(1), "assignment:1", "nobody", "UTC", undefined, FR_TONGUE), null);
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

/** The handler's delegation d1 (assignment:2) has itself asked d2 (assignment:3), which has asked d3 (assignment:4). */
const nested = () => {
  const r = card(3);
  r.parties[3]!.owner = "assignment:2"; r.parties[3]!.depth = 2;
  r.parties[4]!.owner = "assignment:3"; r.parties[4]!.depth = 3;
  r.exchanges[2] = exchange("assignment:2", "assignment:3", ["m2"]) as never;
  r.exchanges[3] = exchange("assignment:3", "assignment:4", ["m3"]) as never;
  return r;
};

test("the breadcrumb is the chain of owners from the handler down to the centre, and is deduced from the centre alone", () => {
  const r = nested();
  assert.deepEqual(cardRelationsTrail(r, "assignment:1").map((p) => p.name), ["card-42"]);
  assert.deepEqual(cardRelationsTrail(r, "assignment:4").map((p) => p.name), ["card-42", "d1", "d2", "d3"]);
  assert.deepEqual(cardRelationsTrail(r, "nobody").map((p) => p.name), ["card-42"], "an unknown centre is the handler");
});

test("going up is one step along the chain, and nothing at the handler", () => {
  const r = nested();
  assert.equal(cardRelationsUp(r, "assignment:4"), "assignment:3");
  assert.equal(cardRelationsUp(r, "assignment:2"), "assignment:1");
  assert.equal(cardRelationsUp(r, "assignment:1"), null);
});

test("the address names the centre by its assignment; a name nobody bears, or the Director's, brings back the handler", () => {
  const r = card(2);
  assert.equal(cardRelationsCentre(r, "d2"), "assignment:3");
  assert.equal(cardRelationsCentre(r, "card-42"), "assignment:1");
  assert.equal(cardRelationsCentre(r, "nope"), "assignment:1");
  assert.equal(cardRelationsCentre(r, "Directeur"), "assignment:1");
  assert.equal(cardRelationsCentre(r, ""), "assignment:1");
});

test("a delegation at the centre has on top the one who set it off, and on the right the others it spoke to (none here: the star)", () => {
  const r = card(3);
  const around = cardRelationsAround(r, "assignment:3");
  assert.equal(around.top?.key, "assignment:1");
  assert.deepEqual(around.right, []);
  const deep = nested(), inner = cardRelationsAround(deep, "assignment:3");
  assert.equal(inner.top?.key, "assignment:2");
  assert.deepEqual(inner.right.map((p) => p.key), ["assignment:4"]);
});

test("on top, a delegation says it set the centre off, and when", () => {
  const r = nested();
  const label = cardRelationsLabel(r, "assignment:3", "assignment:2", "UTC", FR_TONGUE);
  assert.match(label[0]!, /^d1/);
  assert.equal(label[1], "l'a déclenché · 10:01");
  assert.equal(cardRelationsLabel(r, "assignment:1", "director", "UTC", FR_TONGUE)[1]?.startsWith("crée la carte"), true, "the Director still creates the card");
});

test("the note of a delegation at the centre names who it spoke to and says there is no sub-delegation", () => {
  assert.match(cardRelationsNote(card(3), "assignment:3", FR_TONGUE), /^d2 n'a parlé qu'à card-42 : aucune sous-délégation sur cette carte\.$/);
  assert.equal(cardRelationsNote(card(0), "assignment:1", FR_TONGUE), "card-42 n'a encore sollicité personne : les relations apparaîtront à sa première délégation.");
  assert.equal(cardRelationsNote(card(2), "assignment:1", FR_TONGUE), "");
  assert.equal(cardRelationsNote(nested(), "assignment:3", FR_TONGUE), "");
});

test("the legend names the roles present around the centre, once each, with the colour slot of each", () => {
  const legend = cardRelationsLegend(card(3), "assignment:1", FR_TONGUE);
  assert.deepEqual(legend.map((l) => l.label), ["card-handler", "Directeur", "architect", "reviewer"]);
  assert.equal(legend[1]!.hue, "director");
  assert.equal(legend[2]!.hue, roleHue("architect"));
  assert.deepEqual(cardRelationsLegend(card(3), "assignment:3", FR_TONGUE).map((l) => l.label), ["reviewer", "card-handler"], "the centre's role first, then its owner's");
});

test("on a narrow stage the geometry is the compact one: a smaller circle, bigger bubbles at least, one line of label on the arc", () => {
  const wide = cardRelationsLayout(card(3), "assignment:1", 900), narrow = cardRelationsLayout(card(3), "assignment:1", 390);
  assert.equal(wide.compact, false);
  assert.equal(narrow.compact, true);
  const at = (l: typeof wide, k: string) => l.nodes.find((n) => n.key === k)!;
  assert.ok(Math.hypot(at(narrow, "assignment:2").x, at(narrow, "assignment:2").y) < Math.hypot(at(wide, "assignment:2").x, at(wide, "assignment:2").y));
  assert.equal(at(narrow, "assignment:1").r, 40);
  assert.ok(narrow.nodes.filter((n) => n.slot === "right" && n.label.side === "right").every((n) => n.label.lines <= 1));
  assert.ok(narrow.viewBox[2] < wide.viewBox[2]);
  assert.equal(overlap(cardRelationsLayout(card(20), "assignment:1", 390).nodes), false);
});

// ---------------------------------------------------------------- tools and skills

test("the rings of the centre sit on the same circle as the others, MCP at 9 o'clock, Tools at 10 and Skills at 11", () => {
  const l = cardRelationsLayout(card(2), "assignment:1", 900);
  assert.deepEqual(l.rings.filter((g) => g.kind !== "artifacts").map((g) => [g.who, g.kind, g.mini]), [["assignment:1", "tools", false], ["assignment:1", "skills", false], ["assignment:1", "mcp", false]]);
  const [tools, skills, mcp] = l.rings.filter((g) => g.kind !== "artifacts") as [typeof l.rings[0], typeof l.rings[0], typeof l.rings[0]];
  assert.ok(Math.abs(mcp.x + 262) < 0.1 && Math.abs(mcp.y) < 0.1, "9 o'clock: straight left of the centre");
  assert.ok(Math.abs(Math.hypot(tools.x, tools.y) - 262) < 0.1 && Math.abs(tools.x / 262 - Math.cos((-150 * Math.PI) / 180)) < 0.01);
  assert.ok(Math.abs(skills.y / 262 - Math.sin((-120 * Math.PI) / 180)) < 0.01);
  assert.equal(overlap([...l.nodes, ...l.rings.map((g) => ({ x: g.x, y: g.y, r: g.r }))]), false);
});

test("a ring says what it holds: how many tools and calls, none, unreadable, or that it is being read", () => {
  assert.equal(cardInstrumentsSummary(instruments({ tools: [instruments().tools[0]!] }), "tools", FR_TONGUE), "1 outil · 5 appels");
  assert.equal(cardInstrumentsSummary(instruments(), "tools", FR_TONGUE), "2 outils · 7 appels");
  assert.equal(cardInstrumentsSummary(instruments(), "skills", FR_TONGUE), "1 skill · 2 activations");
  assert.equal(cardInstrumentsSummary(instruments({ skills: [] }), "skills", FR_TONGUE), "aucun");
  assert.equal(cardInstrumentsSummary(instruments({ readable: false, tools: [] }), "tools", FR_TONGUE), "illisibles");
  assert.equal(cardInstrumentsSummary(undefined, "tools", FR_TONGUE), "se lit…");
});

test("a steward's rings say what is on the board: its shared runs after its tools and skills, its servers always", () => {
  const shared = (o: object = {}) => instruments({ board_runs: 2, ...o });
  assert.equal(cardInstrumentsSummary(shared(), "tools", FR_TONGUE), "2 outils · 7 appels + sur le board");
  assert.equal(cardInstrumentsSummary(shared({ skills: [] }), "skills", FR_TONGUE), "aucun + sur le board");
  assert.equal(cardInstrumentsSummary(instruments(), "tools", FR_TONGUE), "2 outils · 7 appels", "a mission has no board part");
  assert.equal(cardInstrumentsSummary(servers({ servers_of_board: true }), "mcp", FR_TONGUE), "7 appels · 2 serveurs · sur le board", "its failures are the board's: not counted");
  assert.equal(cardInstrumentsSummary(instruments({ mcp: "none", servers_of_board: true }), "mcp", FR_TONGUE), "sur le board");
  assert.equal(cardInstrumentsSummary(instruments({ mcp: "unreadable", servers_of_board: true }), "mcp", FR_TONGUE), "sur le board");
  assert.equal(cardInstrumentsEmpty(shared({ tools: [] }), "tools", "t3", FR_TONGUE), "aucun outil appelé + sur le board");
  assert.equal(cardInstrumentsEmpty(shared({ skills: [] }), "skills", "t3", FR_TONGUE), "aucun skill activé par t3 + sur le board");
  assert.equal(cardInstrumentsEmpty(instruments({ mcp: "none", servers_of_board: true }), "mcp", "t3", FR_TONGUE), "sur le board");
  assert.equal(cardInstrumentsEmpty(shared(), "tools", "t3", FR_TONGUE), "", "there is something to list");
});

test("the rows of a steward's open ring end on a pill that is no button: « + n runs sur le board »; its servers are said of the board", () => {
  const last = cardInstrumentRows(instruments({ board_runs: 2 }), "tools", FR_TONGUE).at(-1)!;
  assert.deepEqual([last.id, last.label, last.empty], ["board", "+ 2 runs sur le board", true]);
  assert.equal(cardInstrumentRows(instruments({ board_runs: 1 }), "skills", FR_TONGUE).at(-1)!.label, "+ 1 run sur le board");
  assert.equal(cardInstrumentRows(instruments(), "tools", FR_TONGUE).some((r) => r.empty), false);
  const mcp = cardInstrumentRows(servers({ servers_of_board: true }), "mcp", FR_TONGUE).filter((r) => !r.sub);
  assert.deepEqual(mcp.map((r) => [r.label, r.tone]), [["github · sur le board", undefined], ["sentry · sur le board", undefined], ["linear · sur le board", undefined]]);
});

test("a read keeps its board fields when it is read as of a moment", () => {
  const at = cardInstrumentsAt(instruments({ board_runs: 3, servers_of_board: true }), Date.parse(T(1)));
  assert.deepEqual([at.board_runs, at.servers_of_board], [3, true]);
});

test("the states of an open ring: reading, unreadable, no tool called, no skill activated", () => {
  assert.equal(cardInstrumentsEmpty(undefined, "tools", "t3", FR_TONGUE), "Les outils se lisent…");
  assert.equal(cardInstrumentsEmpty(undefined, "skills", "t3", FR_TONGUE), "Les skills se lisent…");
  assert.equal(cardInstrumentsEmpty(instruments({ readable: false, tools: [] }), "tools", "t3", FR_TONGUE), "outils illisibles")
  assert.equal(cardInstrumentsEmpty(instruments({ readable: false }), "tools", "t3", FR_TONGUE), "", "what was read is given all the same");
  assert.equal(cardInstrumentsEmpty(instruments({ tools: [] }), "tools", "t3", FR_TONGUE), "aucun outil appelé");
  assert.equal(cardInstrumentsEmpty(instruments({ skills: [] }), "skills", "t3", FR_TONGUE), "aucun skill activé par t3");
  assert.equal(cardInstrumentsEmpty(instruments(), "tools", "t3", FR_TONGUE), "");
});

test("the rows of the tools: a pill per tool with its share of the busiest, Bash split into its commands, the Agent tool with its icon", () => {
  const rows = cardInstrumentRows(instruments({ tools: [...instruments().tools, { name: "Agent", uses: 1, commands: [], calls: [] }] }), "tools", FR_TONGUE);
  assert.deepEqual(rows.map((r) => [r.id, r.n, r.sub, r.icon]), [
    ["tool:Bash", 5, false, "tools"], ["cmd:sed", 3, true, undefined], ["cmd:grep", 2, true, undefined], ["tool:Read", 2, false, "tools"], ["tool:Agent", 1, false, "agent"],
  ]);
  assert.equal(rows[0]!.frac, 1);
  assert.equal(rows[3]!.frac, 0.4);
});

test("Bash shows 8 commands at most, then « + n autres » for the rest", () => {
  const commands = Array.from({ length: 11 }, (_, i) => ({ name: `c${i}`, uses: 11 - i }));
  const bash = { name: "Bash", uses: 66, commands, calls: [] };
  const rows = cardInstrumentRows(instruments({ tools: [bash] }), "tools", FR_TONGUE);
  assert.equal(rows.filter((r) => r.sub).length, 9);
  const rest = rows.at(-1)!;
  assert.deepEqual([rest.label, rest.n, rest.id], ["+ 3 autres", 3 + 2 + 1, "tool:Bash"]);
  assert.equal(cardInstrumentRows(instruments({ tools: [{ ...bash, commands: commands.slice(0, 8) }] }), "tools", FR_TONGUE).filter((r) => r.label.startsWith("+")).length, 0);
});

test("the rows of the skills: a pill per skill with its activations", () => {
  assert.deepEqual(cardInstrumentRows(instruments(), "skills", FR_TONGUE).map((r) => [r.id, r.label, r.n]), [["skill:tdd", "tdd", 2]]);
  assert.deepEqual(cardInstrumentRows(undefined, "tools", FR_TONGUE), []);
});

test("an open ring lays its pills in a column on the left, under the head, the commands of Bash indented; one ring is open at a time", () => {
  const l = cardRelationsLayout(card(2), "assignment:1", 900);
  const tray = cardRelationsTray(l, { who: "assignment:1", kind: "tools" }, cardInstrumentRows(instruments(), "tools", FR_TONGUE), "Outils de card-42");
  assert.equal(tray.head.label, "Outils de card-42");
  assert.ok(tray.rows.every((r, i) => i === 0 || r.y > tray.rows[i - 1]!.y), "top to bottom");
  assert.ok(tray.rows.every((r) => r.x < l.rings[0]!.x), "on the left of the ring");
  assert.ok(tray.rows.find((r) => r.sub)!.x > tray.rows[0]!.x);
  assert.equal(cardRelationsTray(l, null, [], "").rows.length, 0);
  assert.equal(tray.bottom, tray.rows.at(-1)!.y);
});

// ---------------------------------------------------------------- the replay

const ms = (min: number) => Date.parse(T(min));
test("at T, a party appears at its first exchange and not before; the Director and the handler are always there", () => {
  const keys = (min: number) => cardRelationsAt(staircase(), ms(min)).parties.map((p) => p.key);
  assert.deepEqual(keys(2), ["director", "assignment:1"]);
  assert.deepEqual(keys(5), ["director", "assignment:1", "assignment:2"]);
  assert.deepEqual(keys(30), ["director", "assignment:1", "assignment:2", "assignment:3", "assignment:4"]);
  assert.equal(cardRelationsAt(staircase(), ms(2), "assignment:4").parties.length, 3, "the centre asked for stays, even before it came in");
});

test("at T, the state is read in `states` at that time, and the card's own is not changed", () => {
  const r = staircase();
  const states = (min: number) => cardRelationsAt(r, ms(min)).parties.map((p) => cardPartyState(p));
  assert.deepEqual(states(10), ["", "running", "running"]);
  assert.deepEqual(states(13), ["", "idle", "done"]);
  assert.deepEqual(states(16), ["", "running", "done", "running"]);
  assert.equal(r.parties[1]!.states.length, 3, "a reading is not modified");
  const live = cardRelationsAt(r, ms(59));
  assert.deepEqual(live.parties.map((p) => cardPartyState(p)), r.parties.map((p) => cardPartyState(p)));
});

test("at T, ↓↑ and the exchanges count only what precedes T; a run not yet over is running", () => {
  const r = staircase();
  const before = cardRelationsAt(r, ms(19)), after = cardRelationsAt(r, ms(21));
  assert.deepEqual(cardExchangeCounts(before, "assignment:1", "assignment:2"), { down: 1, up: 0 });
  assert.deepEqual(cardExchangeCounts(after, "assignment:1", "assignment:2"), { down: 1, up: 1 });
  assert.deepEqual(before.messages.map((m) => m.id), ["m0", "m1", "m2"]);
  assert.equal(before.exchanges.length, 3);
  assert.equal(cardRelationsAt(r, ms(2)).exchanges.length, 1, "an exchange not begun is not there");
  const mid = cardRelationsAt(r, ms(8)).parties[2]!.runs[0]!;
  assert.deepEqual([mid.status, mid.ended_at], ["running", null]);
  assert.equal(cardRelationsAt(r, ms(59)).live, true);
  assert.equal(cardRelationsAt(r, ms(30)).live, false);
});

test("at T, the tools and skills count only the calls before T, and Bash recounts its commands", () => {
  const read = instruments();
  const names = (min: number) => cardInstrumentsAt(read, ms(min)).tools.map((t) => [t.name, t.uses]);
  assert.deepEqual(names(0), []);
  assert.deepEqual(names(1), [["Bash", 2], ["Read", 1]]);
  assert.deepEqual(names(2), [["Bash", 4], ["Read", 2]]);
  assert.deepEqual(cardInstrumentsAt(read, ms(3)).tools[0]!.commands, [{ name: "sed", uses: 3 }, { name: "grep", uses: 2 }]);
  assert.deepEqual(cardInstrumentsAt(read, ms(1)).tools[0]!.commands, [{ name: "sed", uses: 1 }, { name: "grep", uses: 1 }]);
  assert.deepEqual(cardInstrumentsAt(read, ms(1)).skills.map((s) => [s.name, s.uses]), [["tdd", 1]]);
  assert.equal(cardInstrumentsAt(read, ms(0)).skills.length, 0);
  assert.equal(cardInstrumentsAt(read, ms(59)).tools[0]!.uses, 5, "after the last call, all of them");
});

// ---------------------------------------------------------------- MCP

test("the MCP ring says its calls, its servers and how many fail; the three empty states are told apart; a trace without stamps says its total is final", () => {
  assert.equal(cardInstrumentsSummary(servers(), "mcp", FR_TONGUE), "7 appels · 2 serveurs · 1 en échec");
  assert.equal(cardInstrumentsSummary(servers({ connectors: [servers().connectors[0]!, servers().connectors[2]!] }), "mcp", FR_TONGUE), "5 appels · 1 serveur");
  assert.equal(cardInstrumentsSummary(instruments({ mcp: "none" }), "mcp", FR_TONGUE), "aucun MCP configuré");
  assert.equal(cardInstrumentsSummary(instruments({ mcp: "unused" }), "mcp", FR_TONGUE), "aucun appel");
  assert.equal(cardInstrumentsSummary(instruments({ mcp: "unreadable" }), "mcp", FR_TONGUE), "MCP illisibles");
  assert.equal(cardInstrumentsSummary(undefined, "mcp", FR_TONGUE), "se lit…");
  assert.equal(cardInstrumentsSummary(servers({ mcp_timed: false }), "mcp", FR_TONGUE, true), "MCP : total final");
  assert.equal(cardInstrumentsSummary(servers({ mcp_timed: false }), "mcp", FR_TONGUE, false), "7 appels · 2 serveurs · 1 en échec", "the card as it is: no replay, no caveat");
  assert.equal(cardInstrumentsSummary(servers(), "mcp", FR_TONGUE, true), "7 appels · 2 serveurs · 1 en échec", "stamped: the cursor moves it");
});

test("an open MCP ring with nothing to list says why", () => {
  assert.equal(cardInstrumentsEmpty(instruments({ mcp: "none" }), "mcp", "Ravel", FR_TONGUE), "aucun MCP configuré");
  assert.equal(cardInstrumentsEmpty(instruments({ mcp: "unused" }), "mcp", "Ravel", FR_TONGUE), "aucun appel");
  assert.equal(cardInstrumentsEmpty(instruments({ mcp: "unreadable" }), "mcp", "Ravel", FR_TONGUE), "MCP illisibles");
  assert.equal(cardInstrumentsEmpty(undefined, "mcp", "Ravel", FR_TONGUE), "Les MCP se lisent…");
  assert.equal(cardInstrumentsEmpty(servers(), "mcp", "Ravel", FR_TONGUE), "", "servers to list: nothing to say");
});

test("the MCP pills: a pill per server, its tools under it as sub-pills, a server never called grey and a failing one bad", () => {
  const rows = cardInstrumentRows(servers(), "mcp", FR_TONGUE);
  assert.deepEqual(rows.map((r) => [r.id, r.label, r.n, r.sub]), [
    ["srv:github", "github", 5, false], ["srv:github:get_pull_request", "get_pull_request", 3, true], ["srv:github:create_pull_request", "create_pull_request", 2, true],
    ["srv:sentry", "sentry · en échec", 2, false], ["srv:sentry:search", "search", 2, true],
    ["srv:linear", "linear · non utilisé", 0, false],
  ]);
  assert.deepEqual(rows.filter((r) => !r.sub).map((r) => r.tone), [undefined, "bad", "unused"]);
  assert.ok(rows.filter((r) => !r.sub).every((r) => r.icon === "mcp"));
  assert.equal(rows[0]!.frac, 1);
  assert.deepEqual(cardInstrumentRows(instruments(), "mcp", FR_TONGUE), []);
});

test("replaying, the MCP calls stop at the cursor when every one is stamped, and keep their totals when one is not", () => {
  const at = (min: number, read = servers()) => cardInstrumentsAt(read, ms(min));
  assert.equal(at(0).connectors.reduce((n, c) => n + c.calls, 0), 0);
  const one = at(1);
  assert.deepEqual(one.connectors.map((c) => [c.name, c.calls]), [["github", 1], ["linear", 0], ["sentry", 0]], "a server declared stays, with no call yet, last and by name");
  assert.deepEqual(one.connectors[0]!.tools.map((x) => [x.name, x.uses]), [["get_pull_request", 1]]);
  assert.equal(one.connectors[2]!.failing, true, "its status is not a thing of time");
  assert.equal(at(5).connectors.reduce((n, c) => n + c.calls, 0), 7);
  const final = at(0, servers({ mcp_timed: false }));
  assert.deepEqual(final.connectors.map((c) => c.calls), [5, 2, 0], "an untimed trace: the totals at any cursor");
});

test("between two times, each run begun is an activation, with who set it off", () => {
  const r = staircase();
  assert.deepEqual(cardActivations(r, ms(0), ms(10)), [{ key: "assignment:2", by: "assignment:1" }]);
  assert.deepEqual(cardActivations(r, ms(5), ms(30)).map((a) => [a.key, a.by]), [["assignment:3", "assignment:1"], ["assignment:4", "assignment:2"]], "the start itself is behind the first time");
  assert.deepEqual(cardActivations(r, ms(30), ms(5)), [], "going back is not an activation");
});

test("the frieze: a tick per entry at its place on the card's time, stacked when two touch; a trait per message", () => {
  const r = staircase();
  const z = cardFrieze(r, ms(59));
  assert.deepEqual(z.ticks.map((t) => t.n), [1, 2, 3]);
  assert.equal(z.marks.length, r.messages.length);
  assert.ok(z.ticks[0]!.x > 8 && z.ticks[0]!.x < 9, "10:05 on 10:00–10:59");
  assert.deepEqual(z.ticks.map((t) => t.row), [0, 0, 0]);
  const close = cardFrieze({ ...r, parties: r.parties.map((p) => (p.key === "assignment:3" ? { ...p, first_at: T(6) } : p)) } as never, ms(59));
  assert.deepEqual(close.ticks.map((t) => t.row), [0, 1, 0], "10:05 and 10:06 touch: the second sits above");
  assert.equal(close.ticks[1]!.hue, cardHues(r).get("reviewer"), "the colour the card gives the role, not the one its word hashes to");
});

test("the glide closes on its target and says when it is done; a newcomer starts from what it is given", () => {
  const first = cardGlideStep({ x: 0, r: 0 }, { x: 100, r: 20 }, 0.5);
  assert.deepEqual([first.next.x, first.busy], [50, true]);
  assert.deepEqual(cardGlideStep({ x: 99.9, r: 19.9 }, { x: 100, r: 20 }, 0.5), { next: { x: 100, r: 20 }, busy: false });
  assert.deepEqual(cardGlideStep({ x: 0 }, { x: 100 }, 1), { next: { x: 100 }, busy: false }, "under reduced motion it lands at once");
});

test("the exchange chosen is held as a pair, whichever way round its two ends are named; from a centre it is the other end, or none", () => {
  assert.equal(cardPairKey("assignment:2", "assignment:1"), cardPairKey("assignment:1", "assignment:2"));
  assert.equal(cardPairKey("director", "assignment:1"), "assignment:1|director");
  const pair = cardPairKey("assignment:1", "assignment:2");
  assert.equal(cardPickedOf(pair, "assignment:1"), "assignment:2");
  assert.equal(cardPickedOf(pair, "assignment:2"), "assignment:1", "seen from the other end");
  assert.equal(cardPickedOf(pair, "assignment:3"), null, "a pair that does not touch the centre is not one of its exchanges");
  assert.equal(cardPickedOf(null, "assignment:1"), null);
});


// ---------------------------------------------------------------- deposits

/** The staircase where d1 (assignment:2) deposits a Spec at 10:08 and the handler a Spec v2 at 10:30 and a Code at 10:31, d1 a Spec again at 10:40. */
function deposits() {
  const r = staircase();
  r.messages.push(deposit("j1", "assignment:2", "spec", 1, 8), deposit("j2", "assignment:1", "spec", 2, 30), deposit("j3", "assignment:1", "code", 1, 31), deposit("j4", "assignment:2", "spec", 3, 40));
  const [, root, d1] = r.parties as unknown as { artifacts: unknown[] }[];
  d1!.artifacts = [artifact("spec", 3, ["j1", "j4"])];
  root!.artifacts = [artifact("spec", 2, ["j2"]), artifact("code", 1, ["j3"])];
  return r;
}

test("between two times, each deposit made is a sign for its party, in time order; the first time is out, the last is in, and going back is none", () => {
  const r = deposits();
  assert.deepEqual(cardDeposits(r, ms(0), ms(59)).map((d) => [d.key, d.type]), [["assignment:2", "spec"], ["assignment:1", "spec"], ["assignment:1", "code"], ["assignment:2", "spec"]]);
  assert.deepEqual(cardDeposits(r, ms(8), ms(30)).map((d) => d.key), ["assignment:1"], "10:08 is behind the first time, 10:30 is up to the last");
  assert.deepEqual(cardDeposits(r, ms(59), ms(0)), [], "going back is not a deposit");
  assert.deepEqual(cardDeposits(staircase(), ms(0), ms(59)), [], "a message is not a deposit");
});

test("the card at a time cuts the deposits of a party and the version shown is the one of the last deposit left", () => {
  const r = deposits(), at = (min: number) => cardRelationsAt(r, ms(min));
  const shown = (min: number, key: string) => at(min).parties.find((p) => p.key === key)!.artifacts.map((a) => [a.type, a.version, a.deposits.length]);
  assert.deepEqual(shown(9, "assignment:2"), [["spec", 1, 1]]);
  assert.deepEqual(shown(45, "assignment:2"), [["spec", 3, 2]]);
  assert.deepEqual(shown(20, "assignment:1"), [], "nothing deposited yet: no type");
  assert.deepEqual(shown(31, "assignment:1"), [["spec", 2, 1], ["code", 1, 1]]);
  assert.deepEqual(at(9).messages.filter((m) => m.kind === "deposit").map((m) => m.id), ["j1"]);
});

test("the frieze draws the deposits apart from the messages: a deposit is no trait", () => {
  const r = deposits(), z = cardFrieze(r, ms(59));
  assert.equal(z.marks.length, staircase().messages.length, "the traits are the messages alone");
  assert.equal(z.deposits.length, 4);
  assert.ok(z.deposits[0]!.x > 13 && z.deposits[0]!.x < 14, "10:08 on 10:00–10:59");
  assert.deepEqual(z.deposits.map((d) => d.key), ["assignment:2", "assignment:1", "assignment:1", "assignment:2"]);
});

// ---- the rings of the delegations (card 179): outside the star, at equal angles, touching nothing, and still when the choice moves

/** A card with long names (as « Clara Schumann · pour Bach »), one agent at work, one bubble stacked (two missions) and a deposit. */
function crowded(n: number) {
  const r = card(n);
  const names = ["Clara Schumann · pour Bach", "Chopin · pour Bach", "Farrenc · pour Bach", "Vivaldi · pour Bach", "Ravel · pour Bach", "Satie · pour Bach"];
  r.parties.slice(2).forEach((p, i) => { Object.assign(p, { name: names[i % names.length]!, persona: i % 2 ? "Reviewer" : "", cost_usd: [2.3, 0.7, 3.5, 0, 1.2, 0.4][i % 6]! + i }); });
  const first = r.parties[2] as unknown as { missions: unknown[]; sessions: number; states: unknown[] };
  if (n > 1) { first.missions = [mission("assignment:2", "a"), mission("assignment:98", "b")]; first.sessions = 5; }
  if (n > 3) (r.parties[5] as unknown as { states: unknown[] }).states = [{ at: T(0), state: "running" }];
  return r;
}
/** The same card seen from the delegation `assignment:2`: its owner (the handler) is on top and holds rings, `n` delegations of its own on the right. */
function deep(n: number) {
  const r = crowded(n + 1);
  for (let i = 3; i < n + 3; i++) r.exchanges.push(exchange("assignment:2", `assignment:${i}`, [`m${i - 1}`]) as never);
  return r;
}

type Rect = { x: number; y: number; w: number; h: number };
type Disc = { x: number; y: number; r: number };
const GAP = 0;
const hitsDisc = (a: Disc, b: Disc) => Math.hypot(a.x - b.x, a.y - b.y) < a.r + b.r + GAP;
const hitsBox = (c: Disc, b: Rect) => Math.hypot(Math.max(b.x - c.x, 0, c.x - (b.x + b.w)), Math.max(b.y - c.y, 0, c.y - (b.y + b.h))) < c.r + GAP;
const hitsBoxes = (a: Rect, b: Rect) => a.x < b.x + b.w + GAP && b.x < a.x + a.w + GAP && a.y < b.y + b.h + GAP && b.y < a.y + a.h + GAP;

/** What touches in a state of the star, as sentences: « Outils de d3 ✕ libellé de d2 (n=4, choisi d3, 900) ». */
function clashes(r: CardRelationsRead, centre: string, width: number, n: number, selected: string | null): string[] {
  const l = cardRelationsLayout(r, centre, width, selected), out: string[] = [], where = `n=${n}, choisi ${selected ? (r.parties.find((p) => p.key === selected)!.name.split(" ")[0]) : "aucun"}, ${width}`;
  const name = (k: string) => r.parties.find((p) => p.key === k)!.name.split(" ")[0]!;
  const word = { tools: "Outils", skills: "Skills", mcp: "MCP", artifacts: "Artefacts" };
  const minis = l.rings.filter((g) => g.mini), all = l.rings;
  const ringName = (g: CardRelationsRing) => `${word[g.kind]} de ${name(g.who)}`;
  const boxes = l.nodes.filter((x) => x.label.lines > 0).map((x) => ({ name: `libellé de ${name(x.key)}`, box: x.label.box, who: x.key }));
  for (const m of minis) {
    const q = l.nodes.find((x) => x.key === m.who)!;
    if (Math.hypot(m.x, m.y) <= Math.hypot(q.x, q.y)) out.push(`${ringName(m)} du côté intérieur (${where})`);
    for (const x of l.nodes) if (hitsDisc(m, x)) out.push(`${ringName(m)} ✕ bulle de ${name(x.key)} (${where})`);
    for (const g of all) if (g !== m && hitsDisc(m, g)) out.push(`${ringName(m)} ✕ ${ringName(g)}${g.mini ? "" : " (centre)"} (${where})`);
    for (const b of boxes) if (hitsBox(m, b.box)) out.push(`${ringName(m)} ✕ ${b.name} (${where})`);
    // its label: against bubbles, rings and every other box
    const lab = { ...m.label.box };
    for (const x of l.nodes) if (hitsBox(x, lab)) out.push(`libellé de ${ringName(m)} ✕ bulle de ${name(x.key)} (${where})`);
    for (const g of all) if (hitsBox(g, lab)) out.push(`libellé de ${ringName(m)} ✕ ${ringName(g)} (${where})`);
    for (const b of boxes) if (hitsBoxes(lab, b.box)) out.push(`libellé de ${ringName(m)} ✕ ${b.name} (${where})`);
    for (const g of all) if (g !== m && hitsBoxes(lab, g.label.box)) out.push(`libellé de ${ringName(m)} ✕ libellé de ${ringName(g)} (${where})`);
    // inside the frame
    const [vx, vy, vw, vh] = l.viewBox;
    for (const b of [{ x: m.x - m.r, y: m.y - m.r, w: 2 * m.r, h: 2 * m.r }, lab]) if (b.x < vx || b.y < vy || b.x + b.w > vx + vw || b.y + b.h > vy + vh) out.push(`${ringName(m)} coupé par le bord (${where})`);
  }
  // equal distance and equal angles, around each bubble that has its four rings (chosen: with its three instruments)
  if (!l.compact) for (const q of l.nodes) {
    const mine = minis.filter((m) => m.who === q.key);
    if (mine.length < 4) continue;
    const d = mine.map((m) => Math.hypot(m.x - q.x, m.y - q.y)), a = mine.map((m) => (Math.atan2(m.y - q.y, m.x - q.x) * 180) / Math.PI).sort((p, s) => p - s);
    if (Math.max(...d) - Math.min(...d) > 0.5) out.push(`anneaux de ${name(q.key)} pas sur un même cercle (${where})`);
    const steps = a.slice(1).map((v, i) => v - a[i]!);
    if (Math.max(...steps) - Math.min(...steps) > 0.5) out.push(`anneaux de ${name(q.key)} pas à angles égaux (${where})`);
  }
  // an unfolded list: neither its head nor its pills under a mini ring
  const rows = cardInstrumentRows(instruments(), "tools", FR_TONGUE);
  for (const g of all) {
    const tray = cardRelationsTray(l, { who: g.who, kind: g.kind }, rows, "Outils de card-42 et de la suite");
    const pieces: Rect[] = [{ x: tray.head.x, y: tray.head.y - 14, w: 200, h: 18 }, ...tray.rows.map((row) => ({ x: row.x, y: row.y - 14, w: row.w, h: 28 }))];
    for (const m of minis) for (const p of pieces) if (hitsBox(m, p)) out.push(`${ringName(m)} ✕ liste dépliée de ${ringName(g)} (${where})`);
  }
  return out;
}

test("the rings of a delegation are outside the star, equally spaced, and touch no bubble, ring, label or list, with any of 1 to 6 delegations chosen in turn or none", () => {
  const found: string[] = [];
  for (const width of [900, 500]) for (let n = 1; n <= 6; n++) {
    const r = crowded(n);
    for (const selected of [null, ...r.parties.slice(2).map((p) => p.key)]) found.push(...clashes(r, "assignment:1", width, n, selected));
  }
  // seen from a delegation, the one on top (its owner) has rings too
  for (let n = 1; n <= 4; n++) {
    const r = deep(n);
    for (const selected of [null, "assignment:1", ...Array.from({ length: n }, (_, i) => `assignment:${i + 3}`)]) for (const width of [900, 500]) found.push(...clashes(r, "assignment:2", width, n, selected));
  }
  assert.deepEqual(found, []);
});

test("the Artefacts ring and the frame of a delegation stay where they are whether it is chosen, another is, or none is", () => {
  for (const width of [900, 500]) for (let n = 1; n <= 6; n++) {
    const r = crowded(n), keys = r.parties.slice(2).map((p) => p.key);
    const at = (selected: string | null) => { const l = cardRelationsLayout(r, "assignment:1", width, selected); return { view: l.viewBox, art: Object.fromEntries(l.rings.filter((g) => g.kind === "artifacts").map((g) => [g.who, [g.x, g.y]])) }; };
    const none = at(null);
    for (const k of keys) assert.deepEqual(at(k), none, `n=${n}, ${k} chosen`);
  }
});

test("a chosen delegation's label moves inside the star on a ground, and the others' keep their name alone; with 7 and 20 delegations nothing breaks", () => {
  const r = crowded(4), l = cardRelationsLayout(r, "assignment:1", 900, "assignment:3");
  const sides = Object.fromEntries(l.nodes.map((x) => [x.key, [x.label.side, x.label.lines]]));
  assert.equal(sides["assignment:3"]![0], "inside");
  assert.ok(l.nodes.filter((x) => x.slot === "right" && x.key !== "assignment:3").every((x) => x.label.lines <= 1));
  assert.ok(Math.hypot(l.nodes.find((x) => x.key === "assignment:3")!.label.box.x, 0) >= 0);
  for (const n of [7, 20]) {
    const crowd = cardRelationsLayout(crowded(n), "assignment:1", 900, "assignment:4");
    for (const g of crowd.rings) assert.ok([g.x, g.y, g.r, g.label.box.x, g.label.box.y].every(Number.isFinite), `n=${n}`);
    assert.ok(crowd.viewBox.every(Number.isFinite));
  }
});

test("a chosen delegate has its three mini rings; the Director and the centre have none", () => {
  const l = cardRelationsLayout(card(3), "assignment:1", 900, "assignment:3");
  assert.deepEqual(l.rings.filter((g) => g.mini && g.kind !== "artifacts").map((g) => [g.who, g.kind]), [["assignment:3", "tools"], ["assignment:3", "skills"], ["assignment:3", "mcp"]]);
  assert.equal(cardRelationsLayout(card(3), "assignment:1", 900, "director").rings.filter((g) => g.mini && g.kind !== "artifacts").length, 0);
  assert.equal(cardRelationsLayout(card(3), "assignment:1", 900, "assignment:1").rings.filter((g) => g.mini && g.kind !== "artifacts").length, 0);
});

test("every mission has an Artefacts ring, the centre's on the circle at 8 o'clock; the Director has none; compact keeps its own angles", () => {
  const rings = cardRelationsLayout(card(2), "assignment:1", 900).rings.filter((g) => g.kind === "artifacts");
  assert.deepEqual(rings.map((g) => [g.who, g.mini]), [["assignment:1", false], ["assignment:2", true], ["assignment:3", true]]);
  for (const width of [900, 500]) {
    const l = cardRelationsLayout(card(3), "assignment:1", width);
    const art = l.rings.find((g) => g.who === "assignment:1" && g.kind === "artifacts")!;
    assert.ok(Math.abs(Math.hypot(art.x, art.y) - l.radius) <= 1 && Math.abs((Math.atan2(art.y, art.x) * 180) / Math.PI - 150) < 0.5);
    assert.ok(l.rings.every((g) => [g.label.dx, g.label.dy, g.label.box.w].every(Number.isFinite) && g.label.box.w > 0), `every ring says where its label is (width ${width})`);
  }
});

test("the guide circle passes through the Director, every delegate and the centre's four rings, and follows the compact size", () => {
  assert.equal(cardRelationsLayout(card(3), "assignment:1", 900).radius, 262);
  assert.equal(cardRelationsLayout(card(3), "assignment:1", 500).radius, 215);
  for (const width of [900, 500]) for (const n of [3, 8]) {
    const l = cardRelationsLayout(card(n), "assignment:1", width);
    for (const x of [...l.nodes.filter((o) => o.slot !== "centre"), ...l.rings.filter((g) => !g.mini)]) assert.ok(Math.abs(Math.hypot(x.x, x.y) - l.radius) <= 1, `on the circle (n=${n}, width ${width})`);
  }
});

test("the column of an open ring stays clear of the centre's Artefacts ring", () => {
  for (const width of [900, 500]) {
    const l = cardRelationsLayout(card(3), "assignment:1", width);
    const art = l.rings.find((g) => g.who === "assignment:1" && g.kind === "artifacts" && !g.mini)!;
    const open: [CardRingKind, CardInstrumentRow[]][] = [
      ["tools", cardInstrumentRows(instruments(), "tools", FR_TONGUE)], ["skills", cardInstrumentRows(instruments(), "skills", FR_TONGUE)],
      ["mcp", cardInstrumentRows(servers(), "mcp", FR_TONGUE)], ["artifacts", cardArtifactRows(deposits().parties[1]!)],
    ];
    for (const [kind, rows] of open) {
      const tray = cardRelationsTray(l, { who: "assignment:1", kind }, rows, "head");
      assert.ok(tray.rows.length > 0, kind);
      for (const row of tray.rows) {
        const h = row.sub ? 22 : 28, nx = Math.max(row.x, Math.min(art.x, row.x + row.w)), ny = Math.max(row.y - h / 2, Math.min(art.y, row.y + h / 2));
        assert.ok(Math.hypot(art.x - nx, art.y - ny) > art.r, `a pill of ${kind} clear of Artefacts (width ${width})`);
      }
      if (width === 500) assert.ok(tray.head.y - 12 >= art.y + art.r, `the head of ${kind} under the ring`);
    }
  }
});

test("the ring says its deposits, and its pills are a label and version per type, in the order of the first deposit", () => {
  const p = deposits().parties[1]!;
  assert.equal(cardArtifactsSummary(p, FR_TONGUE), "2 types · 2 dépôts");
  assert.equal(cardArtifactsSummary(deposits().parties[2]!, FR_TONGUE), "1 type · 2 dépôts");
  assert.deepEqual(cardArtifactRows(p).map((r) => [r.id, r.label, r.n]), [["art:spec", "Spec v2", 1], ["art:code", "Code v1", 1]]);
  assert.equal(cardArtifactsSummary(party("x") as never, FR_TONGUE), "aucun");
  assert.deepEqual(cardArtifactRows(party("x") as never), []);
});


// ---- a party of several missions: one stacked bubble (card 97)

/** A card whose d1 is one party of two missions (the older `assignment:2`, the newer `assignment:9`), over 5 sessions; the older is over, the newer runs. */
function stacked() {
  const r = card(2);
  const d1 = r.parties[2]!;
  d1.sessions = 5;
  d1.missions = [mission("assignment:2", "d1", [{ at: T(5), state: "running" }, { at: T(12), state: "done" }]), mission("assignment:9", "d1-bis", [{ at: T(20), state: "running" }])];
  return r;
}

test("the address names the centre by any mission of a party, the older's name or the newer's", () => {
  const r = stacked();
  assert.equal(cardRelationsCentre(r, "d1"), "assignment:2");
  assert.equal(cardRelationsCentre(r, "d1-bis"), "assignment:2");
  assert.equal(cardRelationsCentre(r, "d2"), "assignment:3");
});

test("a stacked bubble counts its missions that run, read at the instant shown: live, then at the cursor", () => {
  const r = stacked(), d1 = r.parties[2]!;
  assert.equal(cardMissionsRunning(d1), 1);
  assert.equal(cardMissionsRunning(cardRelationsAt(r, Date.parse(T(8)), "assignment:2").parties[2]!), 1, "at 10:08 the older one runs");
  assert.equal(cardMissionsRunning(cardRelationsAt(r, Date.parse(T(15)), "assignment:2").parties[2]!), 0, "at 10:15 both are over");
  assert.equal(cardMissionsRunning(cardRelationsAt(r, Date.parse(T(25)), "assignment:2").parties[2]!), 1, "at 10:25 the newer runs");
});

test("the badge says the missions and the sessions of a party, and the sessions alone when it has one mission", () => {
  const r = stacked();
  assert.equal(cardPartyBadge(r.parties[2]!, FR_TONGUE), "2 missions · 5 sessions");
  r.parties[3]!.sessions = 3;
  assert.equal(cardPartyBadge(r.parties[3]!, FR_TONGUE), "3 sessions");
  assert.equal(cardPartyBadge(r.parties[1]!, FR_TONGUE), "");
});

test("a party of an agent that also works under another parent says under whom", () => {
  const r = card(2);
  r.parties.push(party("assignment:7", { name: "d1-ailleurs", role: "architect", owner: "assignment:3", owner_name: "d2", also: ["assignment:2"] }) as never);
  r.parties[2]!.also = ["assignment:7"];
  assert.equal(cardAlsoNote(r, r.parties[2]!, FR_TONGUE), "aussi sous d2");
  assert.equal(cardAlsoNote(r, r.parties[4]!, FR_TONGUE), "aussi sous card-42");
  assert.equal(cardAlsoNote(r, r.parties[3]!, FR_TONGUE), "");
});

/** The handler told a steward outside the card (m9, off the handler), and d1 told its brother d2 (m10, off the handler); d1 answered the handler (m11, not). */
function offHandler() {
  const r = card(2);
  r.parties.push(party("session:steward", { kind: "other", name: "steward-x", depth: 0, cost_usd: 0, states: [] }) as never);
  r.messages.push(
    message("m9", "assignment:1", "session:steward", { lateral: true, at: T(3), to_name: "steward-x" }) as never,
    message("m10", "assignment:2", "assignment:3", { lateral: true, at: T(4) }) as never,
    message("m11", "assignment:2", "assignment:1", { lateral: false, at: T(5) }) as never,
  );
  r.exchanges.push({ ...exchange("session:steward", "assignment:1", ["m9"], 0, 1), lateral: 1 } as never, { ...exchange("assignment:2", "assignment:3", ["m10"]), lateral: 1 } as never);
  return r;
}

test("an outside party the centre wrote beyond its handler is drawn on the right, one it only heard from still is not", () => {
  assert.deepEqual(cardRelationsAround(offHandler(), "assignment:1").right.map((p) => p.key), ["assignment:2", "assignment:3", "session:steward"]);
  const heard = card(1);
  heard.parties.push(party("engine:x", { kind: "other", depth: 0 }) as never);
  heard.exchanges.push({ ...exchange("engine:x", "assignment:1", ["m9"]), lateral: 0 } as never);
  assert.deepEqual(cardRelationsAround(heard, "assignment:1").right.map((p) => p.key), ["assignment:2"]);
});

test("the off-handler contacts of the centre and of what is under it, in time order, each with the exchange it opens", () => {
  const r = offHandler();
  assert.deepEqual(cardOffHandler(r, "assignment:1").map((c) => [c.id, c.from, c.to_name, c.pair]), [["m9", "card-42", "steward-x", "assignment:1|session:steward"], ["m10", "d1", "d2", "assignment:2|assignment:3"]]);
  assert.deepEqual(cardOffHandler(r, "assignment:2").map((c) => c.id), ["m10"], "d1 sits under the handler, not the other way round");
  assert.deepEqual(cardOffHandler(r, "assignment:3"), []);
});

test("with no contact beyond the handler the list is empty", () => {
  assert.deepEqual(cardOffHandler(card(3), "assignment:1"), []);
});

test("the session of a party's conversation is the one of its latest run; none for the Director, a stranger or a party with no run", () => {
  const r = relationsFixture.card(2);
  assert.equal(cardPartySession(r, "assignment:1"), "s1");
  assert.equal(cardPartySession(r, "director"), null);
  assert.equal(cardPartySession(r, "assignment:9"), null);
  assert.equal(cardPartySession(r, null), null);
  assert.equal(cardPartySession(null, "assignment:1"), null);
  r.parties.find((p) => p.key === "assignment:2")!.runs = [];
  assert.equal(cardPartySession(r, "assignment:2"), null);
});

test("a steward whose exchange is not off the handler is drawn on the right, one that is no agent and heard of no signal still is not", () => {
  const r = stewarded();
  assert.deepEqual(cardRelationsAround(r, "assignment:1").right.map((p) => p.key), ["assignment:2", "assignment:9"]);
  r.parties.push(party("session:x", { kind: "other", depth: 0 }) as never);
  r.exchanges.push({ ...exchange("session:x", "assignment:1", ["m22"]), lateral: 0 } as never);
  assert.deepEqual(cardRelationsAround(r, "assignment:1").right.map((p) => p.key), ["assignment:2", "assignment:9"]);
});

test("a steward is labelled by its name, its role, and its card work, the cost saying what is counted apart on the board", () => {
  const r = stewarded();
  assert.deepEqual(cardRelationsLabel(r, "assignment:1", "assignment:9", "UTC", FR_TONGUE), ["lander", "Schubert", "10:02–10:25 · ↓1 ↑1 · $0.41 + sur le board"]);
  const shared = stewarded({ board_runs: 2, cost_usd: 0 });
  assert.equal(cardRelationsLabel(shared, "assignment:1", "assignment:9", "UTC", FR_TONGUE)[2]?.endsWith("· sur le board"), true);
  const alone = stewarded({ board_runs: 0 });
  assert.equal(cardRelationsLabel(alone, "assignment:1", "assignment:9", "UTC", FR_TONGUE)[2]?.endsWith("· $0.41"), true);
  assert.equal(cardPartyCost(party("assignment:2", { board_runs: 3 }) as never, FR_TONGUE), "$1.00", "a mission never says it");
});

test("the exchange with a steward is a message either way, with the steward's post in the panel, never an order nor a report", () => {
  const view = cardExchangeView(stewarded(), "assignment:1", "assignment:9", "UTC", undefined, FR_TONGUE)!;
  assert.equal(view.what, "steward du board · landing");
  assert.deepEqual(view.items.map((i) => i.route.split(" · ").at(-1)), ["message", "message"]);
  const task = stewarded({ post: "watch", post_name: "" });
  assert.equal(cardExchangeView(task, "assignment:1", "assignment:9", "UTC", undefined, FR_TONGUE)!.what, "steward du board · tâche");
});

test("an exchange with a steward is neither off the handler nor on the frieze's signal", () => {
  const r = stewarded();
  assert.deepEqual(cardOffHandler(r, "assignment:1"), []);
  assert.equal(cardFrieze(r, ms(59)).marks.some((m) => m.lateral), false);
});

// ---- card 209 T3: the post tag on a steward's line (variant A)

const edgeOf = (r: CardRelationsRead, key: string, width = 900) => cardRelationsLayout(r, "assignment:1", width, null, FR_TONGUE).edges.find((e) => e.key === key)!;

test("a steward's line carries a post tag « steward · landing » at 0.58 of the line towards its bubble, as wide as its text", () => {
  const e = edgeOf(stewarded(), "assignment:9");
  assert.equal(e.lateral, false);
  assert.deepEqual([e.tag?.kind, e.tag?.text, e.tag?.full], ["post", "steward · landing", "steward · landing"]);
  assert.ok(Math.abs(e.tag!.x - (e.x1 + 0.58 * (e.x2 - e.x1))) < 0.01 && Math.abs(e.tag!.y - (e.y1 + 0.58 * (e.y2 - e.y1))) < 0.01);
  assert.equal(e.tag!.w, Math.round("steward · landing".length * 6.1 + 18));
});

test("a task steward's tag says « steward · tâche »; a post name of more than 18 characters is cut with an ellipsis, the whole name kept in `full`", () => {
  assert.equal(edgeOf(stewarded({ post: "watch", post_name: "" }), "assignment:9").tag?.text, "steward · tâche");
  const long = "a-state-of-24-characters";
  assert.equal(long.length, 24);
  const e = edgeOf(stewarded({ post_name: long }), "assignment:9");
  assert.equal(e.tag?.text, "steward · a-state-of-24-cha…");
  assert.equal(e.tag?.full, `steward · ${long}`);
  assert.equal(e.tag!.w, Math.round(e.tag!.text.length * 6.1 + 18));
  assert.equal(edgeOf(stewarded({ post_name: "x".repeat(18) }), "assignment:9").tag?.text, `steward · ${"x".repeat(18)}`, "18 characters still fit");
});

test("a lateral line to an outside contact keeps its « hors handler » tag, now at 0.58 too; a line with no tag to say has none", () => {
  const r = card(2);
  r.parties.push(party("session:x", { kind: "other", name: "x", depth: 0, cost_usd: 0, states: [] }) as never);
  r.exchanges.push({ ...exchange("session:x", "assignment:1", ["m1"]), lateral: 1 } as never);
  const e = edgeOf(r, "session:x");
  assert.deepEqual([e.tag?.kind, e.tag?.text], ["off", "hors handler"]);
  assert.ok(Math.abs(e.tag!.x - (e.x1 + 0.58 * (e.x2 - e.x1))) < 0.01);
  assert.equal(e.tag!.w, Math.round("hors handler".length * 6.1 + 18));
  assert.equal(edgeOf(r, "assignment:2").tag, undefined);
});

test("on a narrow stage (< 600) the tag is as wide as its text in the compact size, 13px of a 0.6 em face, so the text stays in its pill", () => {
  const COMPACT_CHAR_W = 0.6 * 13, PAD = 18;
  const post = edgeOf(stewarded(), "assignment:9", 500);
  assert.equal(post.tag?.text, "steward · landing");
  assert.ok(post.tag!.w >= post.tag!.text.length * COMPACT_CHAR_W + PAD, `${post.tag!.w} for ${post.tag!.text.length} characters`);
  const r = card(2);
  r.parties.push(party("session:x", { kind: "other", name: "x", depth: 0, cost_usd: 0, states: [] }) as never);
  r.exchanges.push({ ...exchange("session:x", "assignment:1", ["m1"]), lateral: 1 } as never);
  const off = edgeOf(r, "session:x", 500);
  assert.equal(off.tag?.text, "hors handler");
  assert.ok(off.tag!.w >= off.tag!.text.length * COMPACT_CHAR_W + PAD, `${off.tag!.w} for ${off.tag!.text.length} characters`);
  assert.ok(post.tag!.w > edgeOf(stewarded(), "assignment:9", 900).tag!.w, "wider than on the desktop, where the text is 10px");
});

test("a steward is said « steward du board · landing » for a screen reader, and « Schubert · lander » in the legend, with a post pill only when a steward is around", () => {
  const r = stewarded();
  assert.match(cardRelationsAria(r, "assignment:1", "assignment:9", FR_TONGUE), /steward du board · landing/);
  assert.doesNotMatch(cardRelationsAria(r, "assignment:1", "assignment:2", FR_TONGUE), /steward/);
  const legend = cardRelationsLegend(r, "assignment:1", FR_TONGUE);
  assert.ok(legend.some((l) => l.label === "Schubert · lander" && !l.post));
  const pill = legend.filter((l) => l.post);
  assert.deepEqual(pill.map((l) => l.label), ["steward · poste"]);
  assert.equal(pill[0]!.hue, legend.find((l) => l.label === "Schubert · lander")!.hue);
  assert.equal(cardRelationsLegend(card(3), "assignment:1", FR_TONGUE).some((l) => l.post), false);
  assert.equal(cardRelationsLegend(r, "assignment:2", FR_TONGUE).some((l) => l.post), false, "a steward that is not around the centre is not in its legend");
});

test("the line that says a party is a steward is « steward du board · <post> », and only a steward has it", () => {
  const schubert = (o: object = {}) => stewarded(o).parties.find((p) => p.key === "assignment:9")!;
  assert.equal(cardPartyPost(schubert(), FR_TONGUE), "steward du board · landing");
  assert.equal(cardPartyPost(schubert({ post: "watch", post_name: "" }), FR_TONGUE), "steward du board · tâche");
  assert.equal(cardPartyPost(card(1).parties[1]!, FR_TONGUE), "");
});
