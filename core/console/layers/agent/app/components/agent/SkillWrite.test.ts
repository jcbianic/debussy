import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import SkillWrite from "./SkillWrite.vue";

test("a skill is written from its name and what it is for, trimmed; no name, nothing to send", async () => {
  const { find, emitted } = await mount(SkillWrite, { open: true });
  assert.equal((find("button[type=submit]") as HTMLButtonElement).disabled, true);
  const name = find("[data-test=skills-write-name]") as HTMLInputElement;
  name.value = " review ";
  name.dispatchEvent(new Event("input"));
  const description = find("[data-test=skills-write-description]") as HTMLTextAreaElement;
  description.value = " Check a diff ";
  description.dispatchEvent(new Event("input"));
  await nextTick();
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.write, [["review", "Check a diff"]]);
});

test("a refusal of the brick is shown in the dialog", async () => {
  await mount(SkillWrite, { open: true, error: "review existe déjà" });
  assert.match(document.body.textContent!, /review existe déjà/);
});
