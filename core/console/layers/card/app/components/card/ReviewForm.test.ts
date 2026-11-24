import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ReviewForm from "./ReviewForm.vue";

const tick = () => new Promise((r) => setTimeout(r, 0));
const props = { head: "Commenter les lignes 7 à 9", label: "Votre commentaire", placeholder: "…", surface: "file-line" };

test("the field says what it is on, adds nothing empty, and « Ajouter à la revue » emits the text and its files", async () => {
  const { find, emitted } = await mount(ReviewForm, props);
  assert.equal(find("[data-test=review-form-head]")!.textContent, "Commenter les lignes 7 à 9");
  assert.ok((find("[data-test=review-form-add]") as HTMLButtonElement).disabled);
  const field = find("textarea") as HTMLTextAreaElement;
  field.value = "  Lequel d'abord ?  ";
  field.dispatchEvent(new Event("input"));
  await tick();
  find("[data-test=review-form]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await tick();
  assert.deepEqual(emitted.add, [["Lequel d'abord ?", []]]);
  (find("[data-test=review-form-cancel]") as HTMLElement).click();
  assert.deepEqual(emitted.cancel, [[]]);
});

test("on lines, the − and + of its foot ask a unit less or more; elsewhere there are none", async () => {
  const lines = await mount(ReviewForm, { ...props, span: "lignes 7–9", canShrink: true, canGrow: false });
  assert.equal(lines.find("[data-test=source-span]")!.textContent, "lignes 7–9");
  assert.ok((lines.find("[data-test=source-grow]") as HTMLButtonElement).disabled);
  (lines.find("[data-test=source-shrink]") as HTMLElement).click();
  assert.deepEqual(lines.emitted.step, [[-1]]);
  const whole = await mount(ReviewForm, { ...props, head: "Commenter l'ensemble", seed: "à 1:23 : " });
  assert.equal(whole.find("[data-test=source-span]"), null);
  assert.equal((whole.find("textarea") as HTMLTextAreaElement).value, "à 1:23 : ");
});
