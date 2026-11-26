import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import StewardReliefs from "./StewardReliefs.vue";

const text = (el: Element | null): string => { const out: string[] = []; const walk = (n: Node) => { if (n.nodeType === 3) out.push(n.textContent!.trim()); else n.childNodes.forEach(walk); }; walk(el!); return out.filter(Boolean).join(" ").replace(/ ([,.])/g, "$1"); };
const hand = (card: number, more = {}) => ({ card, title: `Carte ${card}`, at: "2026-11-19T13:05:00Z", outcome: "still", keeper: "", n: 1, since: "", to: "", way: "", came_from: 0, passed_to: 0, ...more });
const relief = (n: number, more = {}) => ({ assignment: `assignment:${n}`, n, born_at: `2026-11-19T0${n}:00:00Z`, ended_at: "", live: true, cards: [], ...more });
const agent = (n: number) => ({ key: `assignment:${n}`, name: `lander-${n}`, current: { id: `sess-${n}`, name: `lander-${n}`, label: `lander-${n}`, archived: false } });
const three = [
  relief(3, { cards: [hand(9, { came_from: 2 })] }),
  relief(2, { ended_at: "2026-11-19T03:00:00Z", cards: [hand(9, { passed_to: 3 }), hand(8, { outcome: "left", way: "forward", to: "done" })] }),
  relief(1, { ended_at: "2026-11-19T02:00:00Z", cards: [hand(5, { outcome: "left", way: "back", to: "review" })] }),
];
const props = (reliefs: unknown[]) => ({ reliefs, reliefsOut: 0, now: Date.parse("2026-11-19T20:00:00Z"), agents: [1, 2, 3].map(agent), states: [{ id: "done", label: "Fait" }, { id: "review", label: "Revue" }] });

test("a relief a block, the latest first; only the one at work is unfolded, with its titles and its session", async () => {
  const { findAll, find } = await mount(StewardReliefs, props(three));
  const rows = findAll("[data-test=relief]");
  assert.deepEqual(rows.map((r) => r.querySelector("[data-test=relief-n]")!.textContent), ["#3", "#2", "#1"]);
  assert.deepEqual(rows.map((r) => r.querySelector("[data-test=relief-head]")!.getAttribute("aria-expanded")), ["true", "false", "false"]);
  assert.match(text(rows[0]!.querySelector("[data-test=relief-rows]")), /Carte 9/);
  assert.equal(rows[1]!.querySelector("[data-test=relief-rows]"), null);
  assert.equal(find("[data-test=relief-session] .sess-link")!.getAttribute("href"), "/observability/sessions/sess-3");
});

test("a click on a header unfolds its relief and aria-expanded follows", async () => {
  const { findAll } = await mount(StewardReliefs, props(three));
  const head = () => findAll("[data-test=relief-head]")[1] as HTMLElement;
  head().click();
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(head().getAttribute("aria-expanded"), "true");
  assert.ok(findAll("[data-test=relief]")[1]!.querySelector("[data-test=relief-rows]"));
});

test("a card passed on shows « →3 » under #2 and « 2→ » under #3, each chip with its title", async () => {
  const { findAll } = await mount(StewardReliefs, props(three));
  const chips = (i: number) => findAll("[data-test=relief]")[i]!.querySelectorAll("[data-test=relief-chip]");
  assert.match(text(chips(1)[0]!), /9 →3/);
  assert.equal(chips(0).length, 0, "the relief at work is unfolded: its cards are rows");
  assert.match(text(findAll("[data-test=relief]")[0]!.querySelector("[data-test=relief-row]")), /9 .* reçue de #2/);
  assert.equal(chips(1)[0]!.getAttribute("data-mark"), "passed");
  assert.equal(chips(1)[1]!.getAttribute("data-mark"), "done");
  assert.equal(chips(2)[0]!.getAttribute("data-mark"), "back");
  assert.match(chips(1)[1]!.getAttribute("title")!, /Carte 8 .* Fait .* dite à 14:05/);
  assert.equal(chips(1)[1]!.getAttribute("href"), "/cards/8");
});

test("a relief's head says its span and how many cards it had", async () => {
  const { findAll } = await mount(StewardReliefs, props(three));
  assert.match(text(findAll("[data-test=relief-head]")[1]!), /#2 03:00→04:00 2 cartes/);
  assert.match(text(findAll("[data-test=relief-head]")[0]!), /#3 04:00→… 1 carte/);
});

test("no relief: an empty box that explains; one relief: one block", async () => {
  const empty = await mount(StewardReliefs, props([]));
  assert.equal(empty.findAll("[data-test=relief]").length, 0);
  assert.ok(empty.find("[data-test=reliefs-empty]"));
  const one = await mount(StewardReliefs, props([three[0]]));
  assert.equal(one.findAll("[data-test=relief]").length, 1);
  assert.equal(one.find("[data-test=reliefs-empty]"), null);
});

const many = (k: number) => Array.from({ length: k }, (_, i) => relief(k - i, { ended_at: i ? `2026-11-19T0${k - i + 1}:00:00Z` : "", cards: [hand(100 + k - i)] }));
const wide = (reliefs: unknown[], more = {}) => ({ ...props(reliefs), reliefsOut: 0, now: Date.parse("2026-11-19T20:00:00Z"), ...more });

test("8 reliefs: 4 drawn and « 4 relèves plus anciennes », then the 8 after the click", async () => {
  const { findAll, find } = await mount(StewardReliefs, wide(many(8)));
  assert.equal(findAll("[data-test=relief]").length, 4);
  const more = find("[data-test=reliefs-older]") as HTMLElement;
  assert.match(text(more), /4 relèves plus anciennes/);
  more.click();
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(findAll("[data-test=relief]").length, 8);
  assert.equal(find("[data-test=reliefs-older]"), null);
});

test("a day separator says the day of the reliefs under it", async () => {
  const { findAll } = await mount(StewardReliefs, wide([relief(2, { born_at: "2026-11-19T10:00:00Z" }), relief(1, { born_at: "2026-11-18T10:00:00Z", ended_at: "2026-11-19T10:00:00Z" })]));
  assert.deepEqual(findAll("[data-test=relief-day]").map((d) => text(d)), ["Aujourd'hui", "Hier"]);
});

test("reliefs_out 3 shows the note and no empty relief; none shows no note", async () => {
  const out = await mount(StewardReliefs, wide(three, { reliefsOut: 3 }));
  assert.match(text(out.find("[data-test=reliefs-out]")), /3 relèves hors de la fenêtre des 20 dernières cartes/);
  assert.equal(out.findAll("[data-test=relief]").length, 3);
  const none = await mount(StewardReliefs, wide(three));
  assert.equal(none.find("[data-test=reliefs-out]"), null);
});

test("the unknown relief is a group of its own, last, without « # », with its own drawing", async () => {
  const unknown = relief(0, { assignment: "", born_at: "", ended_at: "", live: false, cards: [hand(4)] });
  const { findAll } = await mount(StewardReliefs, wide([...three, unknown]));
  const rows = findAll("[data-test=relief]");
  assert.equal(rows.length, 4);
  const last = rows[3]!;
  assert.equal(last.hasAttribute("data-unknown"), true);
  assert.doesNotMatch(text(last), /#/);
  assert.match(text(last), /Relève inconnue · traitées avant que les relèves ne soient notées/);
  assert.ok(last.querySelector("[data-test=relief-unknown-icon]"));
});
