import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Awaiting from "./Awaiting.vue";

const wait = (id: number, board = "self") => ({ card: { id, board, title: `Carte ${id}` }, word: "awaits", since: "2026-11-09T19:00:00Z", late: false });

test("the header counts the other cards that await the Director and leads to the one that has waited longest", async () => {
  const { find } = await mount(Awaiting, { others: [wait(8), wait(9)] });
  const link = find("[data-test=card-awaiting]")!;
  assert.equal(link.getAttribute("href"), "/boards/self/cards/8");
  assert.match(link.textContent ?? "", /À vous : 2/);
  assert.equal(link.getAttribute("title"), "Carte 8");
});

test("it shows nothing when no other card awaits", async () => {
  const { find } = await mount(Awaiting, { others: [] });
  assert.equal(find("[data-test=card-awaiting]"), null);
});
