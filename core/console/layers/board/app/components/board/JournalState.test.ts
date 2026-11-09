import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import JournalState from "./JournalState.vue";

test("a board's journal shows all of its cards' lines or those written at one of its states", async () => {
  const { find, findAll, emitted } = await mount(JournalState, { states: [{ id: "todo", label: "À faire" }, { id: "build", label: "Construction" }], modelValue: "" });
  assert.deepEqual(findAll("option").map((o) => o.textContent), ["Tout le board", "À faire", "Construction"]);
  const select = find("[data-test=board-journal-state]") as HTMLSelectElement;
  select.value = "build";
  select.dispatchEvent(new Event("change"));
  assert.deepEqual(emitted["update:modelValue"]?.at(-1), ["build"]);
});
