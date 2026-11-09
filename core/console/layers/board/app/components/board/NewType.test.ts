import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import NewType from "./NewType.vue";

test("a type's form updates the page's model and is sent once it has an id", async () => {
  const forms: unknown[] = [];
  const { find, set, emitted } = await mount(NewType, {
    busy: false, error: "", open: true, form: { id: "", label: "", brief: "" }, "onUpdate:form": (f: unknown) => forms.push(f),
  });
  const send = find("button[type=submit]") as HTMLButtonElement;
  assert.equal(send.disabled, true);
  const id = find("[data-test=board-new-type-id]") as HTMLInputElement;
  id.value = "analyse";
  id.dispatchEvent(new Event("input"));
  await nextTick();
  assert.deepEqual(forms.at(-1), { id: "analyse", label: "", brief: "" });
  await set({ form: { id: "analyse", label: "", brief: "" } });
  assert.equal(send.disabled, false);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.submit, [[]]);
});

test("the gateway's refusal is shown in the form", async () => {
  const { find } = await mount(NewType, { busy: false, error: "le board b a déjà un type de carte carte", open: true, form: { id: "carte", label: "", brief: "" } });
  assert.equal(find("[role=alert]")!.textContent, "le board b a déjà un type de carte carte");
});
