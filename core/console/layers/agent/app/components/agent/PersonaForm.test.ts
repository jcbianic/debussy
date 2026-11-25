import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import PersonaForm from "./PersonaForm.vue";

const existing = { word: "farrenc", name: "Farrenc", face: "avatars/old.png", personality: "Rigoureuse.", agent: "", agent_name: "" };

test("a new persona has no word to edit; the face is chosen among the avatars and saving emits the fields with an empty word", async () => {
  const { find, findAll, emitted } = await mount(PersonaForm, { persona: null, faces: ["avatars/a.png", "avatars/b.png"] });
  assert.equal(find("[data-test=persona-word]"), null);
  assert.equal(findAll("[data-test=persona-face] option").length, 3);  // none + the two avatars
  assert.equal((find("[data-test=persona-save]") as HTMLButtonElement).disabled, true);  // no name yet
  const name = find("[data-test=persona-name]") as HTMLInputElement;
  name.value = "Ravel"; name.dispatchEvent(new Event("input"));
  const face = find("[data-test=persona-face]") as HTMLSelectElement;
  face.value = "avatars/b.png"; face.dispatchEvent(new Event("change"));
  await new Promise((r) => setTimeout(r, 0));
  (find("[data-test=persona-form]") as HTMLFormElement).dispatchEvent(new Event("submit"));
  assert.deepEqual(emitted.save, [["", "Ravel", "avatars/b.png", "", ""]]);
});

test("editing keeps a face outside the instance's avatars, carries the new word as `to` when it changed, and offers to remove", async () => {
  const { find, findAll, emitted } = await mount(PersonaForm, { persona: existing, faces: ["avatars/a.png"] });
  assert.equal(findAll("[data-test=persona-face] option").length, 3);  // none, the persona's own path, the avatar
  assert.equal((find("[data-test=persona-face]") as HTMLSelectElement).value, "avatars/old.png");
  const word = find("[data-test=persona-word]") as HTMLInputElement;
  word.value = "ravel"; word.dispatchEvent(new Event("input"));
  await new Promise((r) => setTimeout(r, 0));
  (find("[data-test=persona-form]") as HTMLFormElement).dispatchEvent(new Event("submit"));
  assert.deepEqual(emitted.save, [["farrenc", "Farrenc", "avatars/old.png", "Rigoureuse.", "ravel"]]);
  (find("[data-test=persona-drop]") as HTMLElement).click();
  assert.deepEqual(emitted.drop, [["farrenc"]]);
});
