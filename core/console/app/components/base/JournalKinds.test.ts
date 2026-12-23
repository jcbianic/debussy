import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import JournalKinds from "./JournalKinds.vue";

test("a journal's lines are all shown or the incidents alone: the choice is the list of kinds kept, empty for all", async () => {
  const { find, findAll, emitted } = await mount(JournalKinds, { modelValue: [] });
  assert.deepEqual(findAll("option").map((o) => o.textContent), ["Tout", "Incidents", "Changements d'état", "Verdicts"]);
  const select = find("[data-test=journal-kinds]") as HTMLSelectElement;
  assert.equal(select.value, "");
  select.value = "incidents";
  select.dispatchEvent(new Event("change"));
  assert.deepEqual(emitted["update:modelValue"]?.at(-1), [["incident"]]);
  select.value = "";
  select.dispatchEvent(new Event("change"));
  assert.deepEqual(emitted["update:modelValue"]?.at(-1), [[]]);
});

test("the incidents show as chosen when the kinds kept are the incident", async () => {
  const { find } = await mount(JournalKinds, { modelValue: ["incident"] });
  assert.equal((find("[data-test=journal-kinds]") as HTMLSelectElement).value, "incidents");
});
