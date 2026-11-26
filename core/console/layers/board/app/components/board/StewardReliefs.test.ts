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
const props = (reliefs: unknown[]) => ({ reliefs, agents: [1, 2, 3].map(agent), states: [{ id: "done", label: "Fait" }, { id: "review", label: "Revue" }] });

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
