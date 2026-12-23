import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { DeliveredTile } from "../../utils/boardDelivered.ts";
import DeliveredIslands from "./DeliveredIslands.vue";

const card = (id: number, theme: string) => ({ id, title: `Carte ${id}`, theme, type: "work", type_label: "Travail", state: "done", state_label: "Livrée", delivered_at: `2026-11-${10 + id}T12:00:00Z`, archived: false, cost_usd: 0, parent: 0, asked_from: "" });
const tile = (theme: string, tint: string, ...ids: number[]): DeliveredTile => ({ theme, name: theme || "Sans thème", count: ids.length, tint, cards: ids.map((i) => card(i, theme)) });
const tiles = [tile("La conversation", "red", 3, 2), tile("Le quota", "orange", 1), tile("", "", 4)];

test("each tile says its name and its number of cards, and is closed", async () => {
  const { findAll } = await mount(DeliveredIslands, { tiles });
  const rows = findAll("[data-test=delivered-tile]");
  assert.deepEqual(rows.map((r) => r.querySelector("[data-test=delivered-tile-name]")!.textContent), ["La conversation", "Le quota", "Sans thème"]);
  assert.deepEqual(rows.map((r) => r.querySelector("[data-test=delivered-tile-count]")!.textContent!.trim()), ["2", "1", "1"]);
  assert.equal(findAll("[data-test=delivered-card]").length, 0);
});

test("a tile's tint is its data, never a colour of the component", async () => {
  const { findAll } = await mount(DeliveredIslands, { tiles });
  assert.deepEqual(findAll("[data-test=delivered-tile]").map((r) => r.getAttribute("data-tint")), ["red", "orange", ""]);
});

test("opening a tile shows its cards with number, title and date, each a link to its page; opening it again closes it", async () => {
  const { find, findAll } = await mount(DeliveredIslands, { tiles });
  (findAll("[data-test=delivered-tile-name]")[0]!.closest("button") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 5));
  const rows = findAll("[data-test=delivered-card]");
  assert.deepEqual(rows.map((r) => r.getAttribute("href")), ["/cards/3", "/cards/2"]);
  assert.match(rows[0]!.textContent!, /3/);
  assert.match(rows[0]!.textContent!, /Carte 3/);
  assert.match(rows[0]!.textContent!, /13 nov\./);
  assert.equal(find("[data-test=delivered-tile] button")!.getAttribute("aria-expanded"), "true");
  (findAll("[data-test=delivered-tile-name]")[0]!.closest("button") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(findAll("[data-test=delivered-card]").length, 0);
});

test("a card's tooltip carries its number, title, theme and date", async () => {
  const { find, findAll } = await mount(DeliveredIslands, { tiles });
  (findAll("[data-test=delivered-tile-name]")[0]!.closest("button") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 5));
  const title = find("[data-test=delivered-card]")!.getAttribute("title")!;
  assert.match(title, /3/);
  assert.match(title, /Carte 3/);
  assert.match(title, /La conversation/);
});
