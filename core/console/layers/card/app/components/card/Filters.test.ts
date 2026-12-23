import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Filters from "./Filters.vue";

test("the list shows the cards not archived or the archived ones, and says which is chosen", async () => {
  const chosen: unknown[] = [];
  const { findAll, set } = await mount(Filters, { shown: "current", "onUpdate:shown": (s: unknown) => chosen.push(s) });
  const [current, mine, archived] = findAll("button") as HTMLButtonElement[];
  assert.deepEqual([current!.textContent, mine!.textContent, archived!.textContent], ["Non archivées", "À vous", "Archivées"]);
  assert.equal(current!.getAttribute("aria-pressed"), "true");
  archived!.click();
  assert.deepEqual(chosen, ["archived"]);
  await set({ shown: "archived" });
  assert.equal(archived!.getAttribute("aria-pressed"), "true");
});

test("« À vous » asks for the cards that await the Director", async () => {
  const chosen: unknown[] = [];
  const { findAll } = await mount(Filters, { shown: "current", "onUpdate:shown": (s: unknown) => chosen.push(s) });
  (findAll("button")[1] as HTMLButtonElement).click();
  assert.deepEqual(chosen, ["mine"]);
});

test("« Gelées » comes after « Archivées » and asks for the frozen cards", async () => {
  const chosen: unknown[] = [];
  const { findAll } = await mount(Filters, { shown: "current", "onUpdate:shown": (s: unknown) => chosen.push(s) });
  const buttons = findAll("button") as HTMLButtonElement[];
  assert.deepEqual(buttons.map((b) => b.textContent), ["Non archivées", "À vous", "Archivées", "Gelées"]);
  buttons[3]!.click();
  assert.deepEqual(chosen, ["frozen"]);
});
