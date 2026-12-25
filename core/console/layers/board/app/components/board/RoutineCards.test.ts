import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import RoutineCards from "./RoutineCards.vue";

const NOW = Date.parse("2026-11-19T10:00:00Z");
const states = [{ id: "todo", label: "À faire", end: "" }, { id: "done", label: "Livrée", end: "success" }];
const card = (id: number, state: string, more = {}) => ({ id, title: `Carte ${id}`, state, archived_at: null, created_at: "2026-11-19T04:12:00Z", ...more });
const base = { cards: [card(52, "todo"), card(51, "done")], total: 2, activity: { "52": { word: "running" } }, states, now: NOW, failure: "" };

test("470:C4 each card is a link to its page with its number, state and date; the total; a routine never run says so", async () => {
  const { find, findAll } = await mount(RoutineCards, base);
  const rows = findAll("[data-test=routine-card]");
  assert.equal(rows.length, 2);
  assert.equal(rows[0]!.getAttribute("href"), "/cards/52");
  assert.match(rows[0]!.textContent!, /52/);
  assert.match(rows[0]!.textContent!, /Carte 52/);
  assert.match(rows[0]!.textContent!, /À faire · En cours/);
  assert.match(rows[0]!.textContent!, /il y a 5 h/);
  assert.match(rows[1]!.textContent!, /Livrée/);
  assert.doesNotMatch(rows[1]!.textContent!, /En cours/);
  assert.equal(find("[data-test=routine-cards-count]")!.textContent!.trim(), "· 2");
  const cut = await mount(RoutineCards, { ...base, total: 47 });
  assert.equal(cut.find("[data-test=routine-cards-count]")!.textContent!.trim(), "· 2 sur 47");
  const none = await mount(RoutineCards, { ...base, cards: [], total: 0 });
  assert.equal(none.findAll("[data-test=routine-card]").length, 0);
  assert.match(none.find("[data-test=routine-cards-none]")!.textContent!, /pas encore passé/);
  const unread = await mount(RoutineCards, { ...base, cards: null, total: 0 });
  assert.equal(unread.find("[data-test=routine-cards-none]")!.textContent!.trim(), "…", "none was said of cards not read yet");
});

test("a failed read says so", async () => {
  const { find } = await mount(RoutineCards, { ...base, failure: "boom" });
  assert.match(find("[data-test=routine-cards-error]")!.textContent!, /boom/);
});

test("670: « Ses cartes » says the card a picking card armed and its state; one that armed nothing keeps its own title", async () => {
  const cards = [card(690, "todo", { picked_by: 0 }), card(689, "done", { picked_by: 688 }), card(688, "done", { picked_by: 0 })];
  const { find, findAll } = await mount(RoutineCards, { ...base, cards, total: 3, activity: {} });
  const rows = findAll("[data-test=routine-card]");
  assert.deepEqual(rows.map((r) => r.querySelector(".routine-card__n")!.textContent!.trim()), ["n° 690", "n° 688"]);
  assert.equal(rows[0]!.querySelector(".routine-card__title")!.textContent!.trim(), "Carte 690");
  assert.equal(rows[1]!.querySelector(".routine-card__title")!.textContent!.trim(), "a armé n° 689 · Carte 689");
  assert.equal(rows[1]!.getAttribute("href"), "/cards/689");
  assert.match(rows[1]!.textContent!, /Livrée/);
  assert.equal(find("[data-test=routine-cards-count]")!.textContent!.trim(), "· 2");
  // Cut short, how many lines the cards not read would make is unknown: no « x sur y » counting cards over lines that group them.
  const cut = await mount(RoutineCards, { ...base, cards, total: 25, activity: {} });
  assert.equal(cut.find("[data-test=routine-cards-count]")!.textContent!.trim(), "· les 2 dernières");
});
