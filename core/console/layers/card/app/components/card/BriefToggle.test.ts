import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import BriefToggle from "./BriefToggle.vue";

test("the description's button says whether it is open, and a click asks to flip it", async () => {
  const { find, set, emitted } = await mount(BriefToggle, { open: false });
  const button = find("[data-test=card-brief-toggle]") as HTMLButtonElement;
  assert.equal(button.getAttribute("aria-expanded"), "false");
  assert.equal(button.getAttribute("aria-label"), "Description");
  button.click();
  assert.deepEqual(emitted["update:open"], [[true]]);
  await set({ open: true });
  assert.equal(button.getAttribute("aria-expanded"), "true");
  button.click();
  assert.deepEqual(emitted["update:open"]?.at(-1), [false]);
});

test("its word is apart from its icon, so the header can leave it out when it is narrow and the name stays", async () => {
  const { find } = await mount(BriefToggle, { open: false });
  assert.equal(find("[data-test=card-brief-toggle] .card-head__label")!.textContent, "Description");
});
