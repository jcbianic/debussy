import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import EditLook from "./EditLook.vue";

const props = (form = { name: "Flux", description: "Court.", icon: "kanban", color: "" }) => ({
  busy: false, error: "", open: true, form, icons: ["kanban", "rocket"], colors: ["red", "blue"],
});

test("the form offers the icons and colours the brick serves, and changes the page's model", async () => {
  const forms: unknown[] = [];
  const { find, findAll } = await mount(EditLook, { ...props(), "onUpdate:form": (f: unknown) => forms.push(f) });
  assert.deepEqual(findAll("[data-test=board-edit-icon] option").map((o) => o.getAttribute("value")), ["kanban", "rocket"]);
  assert.deepEqual(findAll("[data-test=board-edit-color] option").map((o) => o.getAttribute("value")), ["", "red", "blue"]);  // none first
  const icon = find("[data-test=board-edit-icon]") as HTMLSelectElement;
  icon.value = "rocket";
  icon.dispatchEvent(new Event("change"));
  await nextTick();
  assert.deepEqual(forms.at(-1), { name: "Flux", description: "Court.", icon: "rocket", color: "" });
});

test("it cannot be sent without a name, and sending emits submit", async () => {
  const { find, set, emitted } = await mount(EditLook, props({ name: " ", description: "", icon: "kanban", color: "" }));
  assert.equal((find("button[type=submit]") as HTMLButtonElement).disabled, true);
  await set({ form: { name: "Flux", description: "", icon: "kanban", color: "" } });
  assert.equal((find("button[type=submit]") as HTMLButtonElement).disabled, false);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.submit, [[]]);
});

test("the gateway's refusal is shown in the form", async () => {
  const { find } = await mount(EditLook, { ...props(), error: "une icône inconnue" });
  assert.equal(find("[role=alert]")!.textContent, "une icône inconnue");
});
