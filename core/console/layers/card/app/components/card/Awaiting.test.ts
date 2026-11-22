import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Awaiting from "./Awaiting.vue";

const wait = (id: number, board = "self") => ({ card: { id, board, title: `Carte ${id}` }, word: "awaits", since: "2026-11-09T19:00:00Z", late: false, why: "" });

test("the header counts what awaits the Director on the board, as the board does, and leads to the other card that has waited longest", async () => {
  const { find } = await mount(Awaiting, { count: 3, next: wait(8) });
  const link = find("[data-test=card-awaiting]")!;
  assert.equal(link.getAttribute("href"), "/cards/8");
  assert.equal(link.textContent?.trim(), "À vous : 3 · suivante →");
  assert.equal(link.getAttribute("title"), "Carte 8");
});

test("when the open card alone waits, it is counted and leads nowhere", async () => {
  const { find } = await mount(Awaiting, { count: 1 });
  const pill = find("[data-test=card-awaiting]")!;
  assert.equal(pill.getAttribute("href"), null);
  assert.equal(pill.textContent?.trim(), "À vous : 1");
});

test("it shows nothing when nothing awaits", async () => {
  const { find } = await mount(Awaiting, { count: 0 });
  assert.equal(find("[data-test=card-awaiting]"), null);
});
