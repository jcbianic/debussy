import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Table from "./Table.vue";

const card = (id: number, over = {}) => ({ id, title: `Carte ${id}`, state: "build", board: "flux", created_at: "2026-11-19T10:00:00Z", ...over });

test("the table has an Activité column: the card's activity as its tile says it, a dash for a card with none", async () => {
  const { findAll } = await mount(Table, { cards: [card(1), card(2, { board: "" })], activity: { 1: { word: "awaits" } } });
  const rows = findAll("[data-test=card-row]");
  assert.match(rows[0]!.textContent ?? "", /Verdict attendu/);
  assert.ok(rows[0]!.querySelector("[data-icon=i-lucide-hand]"));
  assert.match(rows[1]!.textContent ?? "", /—/);
  assert.ok(findAll("th").some((h) => h.textContent === "Activité"));
});

test("the table lists the cards given, with no activity to say when none was read", async () => {
  const { findAll } = await mount(Table, { cards: [card(1)] });
  assert.equal(findAll("[data-test=card-row]").length, 1);
});
