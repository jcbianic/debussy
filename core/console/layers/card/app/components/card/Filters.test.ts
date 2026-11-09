import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Filters from "./Filters.vue";

test("the list shows the cards not archived or the archived ones, and says which is chosen", async () => {
  const chosen: unknown[] = [];
  const { findAll, set } = await mount(Filters, { shown: "current", "onUpdate:shown": (s: unknown) => chosen.push(s) });
  const [current, archived] = findAll("button") as HTMLButtonElement[];
  assert.deepEqual([current!.textContent, archived!.textContent], ["Actives", "Archivées"]);
  assert.equal(current!.getAttribute("aria-pressed"), "true");
  archived!.click();
  assert.deepEqual(chosen, ["archived"]);
  await set({ shown: "archived" });
  assert.equal(archived!.getAttribute("aria-pressed"), "true");
});
