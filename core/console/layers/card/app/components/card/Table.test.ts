import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import Table from "./Table.vue";

const card = (id: number, over = {}) => ({ id, title: `Carte ${id}`, state: "build", board: "k7m2qx", board_name: "Flux", created_at: "2026-11-19T10:00:00Z", ...over });

test("the table has an Activité column: the card's activity as its tile says it, a dash for a card with none", async () => {
  const { findAll } = await mount(Table, { cards: [card(1), card(2, { board: "", board_name: "" })], activity: { 1: { word: "awaits" } } });
  const rows = findAll("[data-test=card-row]");
  assert.match(rows[0]!.textContent ?? "", /Verdict attendu/);
  assert.ok(rows[0]!.querySelector("[data-icon=i-lucide-hand]"));
  assert.match(rows[1]!.textContent ?? "", /—/);
  assert.ok(findAll("th").some((h) => h.textContent === "Activité"));
});

test("the table names a card's board and does not show its id", async () => {
  const { find } = await mount(Table, { cards: [card(1)] });
  const text = find("[data-test=card-row]")!.textContent ?? "";
  assert.match(text, /Flux/);
  assert.doesNotMatch(text, /k7m2qx/);
});

test("the table lists the cards given, with no activity to say when none was read", async () => {
  const { findAll } = await mount(Table, { cards: [card(1)] });
  assert.equal(findAll("[data-test=card-row]").length, 1);
});

test("a card the brick marks says « N hors plage » with its icon, and only that card: an unmarked or unread one carries nothing", async () => {
  const { findAll } = await mount(Table, { cards: [card(1), card(2), card(3)], activity: { 1: { word: "awaits" }, 2: { word: "awaits" } }, outs: { 1: 3 } });
  const rows = findAll("[data-test=card-row]");
  const out = rows[0]!.querySelector("[data-test=card-out]")!;
  assert.equal(out.textContent!.trim(), "3 hors plage");
  assert.ok(out.querySelector("[data-icon=i-lucide-triangle-alert]"));
  assert.equal(out.getAttribute("aria-label"), "3 hors plage");
  assert.equal(rows[1]!.querySelector("[data-test=card-out]"), null);
  assert.equal(rows[2]!.querySelector("[data-test=card-out]"), null);
});

test("with no marks given the table marks nothing, and a mark the brick gives is drawn without any activity", async () => {
  assert.equal((await mount(Table, { cards: [card(1)], activity: { 1: { word: "awaits" } } })).find("[data-test=card-out]"), null);
  assert.equal((await mount(Table, { cards: [card(1)], outs: { 1: 2 } })).find("[data-test=card-out]")!.textContent!.trim(), "2 hors plage");
});

test("the mark says its words in English", async () => {
  await inLanguage("en", async () => {
    const { find } = await mount(Table, { cards: [card(1)], activity: { 1: { word: "awaits" } }, outs: { 1: 2 } });
    assert.equal(find("[data-test=card-out]")!.textContent!.trim(), "2 out of range");
  });
});

test("a marked card says its badge alone, with no activity before it; an unmarked one keeps its activity", async () => {
  const { findAll } = await mount(Table, { cards: [card(1), card(2)], activity: { 1: { word: "awaits" }, 2: { word: "awaits" } }, outs: { 1: 3 } });
  const rows = findAll("[data-test=card-row]");
  assert.equal(rows[0]!.querySelector(".card-activity"), null);
  assert.ok(rows[1]!.querySelector(".card-activity"));
});
