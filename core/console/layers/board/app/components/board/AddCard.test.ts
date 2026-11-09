import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import AddCard from "./AddCard.vue";

test("a card is added by its trimmed title, and the field empties", async () => {
  const { find, emitted } = await mount(AddCard, { busy: false });
  const title = find("[data-test=board-add-title]") as HTMLInputElement;
  const add = find("[data-test=board-add]") as HTMLButtonElement;
  assert.equal(add.disabled, true);
  title.value = "  Le tableau ";
  title.dispatchEvent(new Event("input"));
  await nextTick();
  assert.equal(add.disabled, false);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.add, [["Le tableau"]]);
  await nextTick();
  assert.equal(title.value, "");
});

test("a blank title adds nothing", async () => {
  const { find, emitted } = await mount(AddCard, { busy: false });
  const title = find("[data-test=board-add-title]") as HTMLInputElement;
  title.value = "   ";
  title.dispatchEvent(new Event("input"));
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.equal(emitted.add, undefined);
});
