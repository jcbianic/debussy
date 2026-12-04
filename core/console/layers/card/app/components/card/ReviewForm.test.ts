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

const typed = async (find: (s: string) => Element | null, text: string) => {
  const field = find("textarea") as HTMLTextAreaElement;
  field.value = text;
  field.dispatchEvent(new Event("input"));
  await tick();
};
const esc = async (find: (s: string) => Element | null) => {
  find("textarea")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await tick();
};

test("👍 adds the mark at once, with the text already written", async () => {
  const bare = await mount(ReviewForm, { ...props, marks: true });
  (bare.find("[data-test=review-form-conform]") as HTMLElement).click();
  assert.deepEqual(bare.emitted.add, [["", [], "conform"]]);
  const worded = await mount(ReviewForm, { ...props, marks: true });
  await typed(worded.find, "Oui, mais.");
  (worded.find("[data-test=review-form-conform]") as HTMLElement).click();
  assert.deepEqual(worded.emitted.add, [["Oui, mais.", [], "conform"]]);
});

test("👎 arms the mark: a pill, « Pourquoi ? », Échap keeps the mark alone and adding sends the reason with it", async () => {
  const alone = await mount(ReviewForm, { ...props, marks: true });
  (alone.find("[data-test=review-form-adjust]") as HTMLElement).click();
  await tick();
  assert.equal(alone.emitted.add, undefined, "arming adds nothing");
  assert.ok(alone.find("[data-test=review-form-armed]"));
  assert.match((alone.find("textarea") as HTMLTextAreaElement).placeholder, /Pourquoi/);
  assert.ok(!(alone.find("[data-test=review-form-add]") as HTMLButtonElement).disabled, "an armed mark enables the queue");
  await esc(alone.find);
  assert.deepEqual(alone.emitted.add, [["", [], "adjust"]]);
  assert.equal(alone.emitted.cancel, undefined);
  const why = await mount(ReviewForm, { ...props, marks: true });
  (why.find("[data-test=review-form-adjust]") as HTMLElement).click();
  await tick();
  await typed(why.find, "  Trop long.  ");
  why.find("[data-test=review-form]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await tick();
  assert.deepEqual(why.emitted.add, [["Trop long.", [], "adjust"]]);
});

test("without `marks` there is no button and Échap cancels; with no mark armed Échap cancels too", async () => {
  const plain = await mount(ReviewForm, props);
  assert.equal(plain.find("[data-test=review-form-conform]"), null);
  assert.equal(plain.find("[data-test=review-form-adjust]"), null);
  await esc(plain.find);
  assert.deepEqual(plain.emitted.cancel, [[]]);
  const marked = await mount(ReviewForm, { ...props, marks: true });
  await esc(marked.find);
  assert.deepEqual(marked.emitted.cancel, [[]]);
  assert.equal(marked.emitted.add, undefined);
});

test("332:C6 the button that adds says its shortcut, and the shortcut adds", async () => {
  const { find, emitted } = await mount(ReviewForm, props);
  const keys = find("[data-test=review-form-add] [data-test=review-form-keys]")!;
  assert.ok(keys.querySelectorAll("kbd").length >= 2, "⌘ and ↵ are drawn by UKbd");
  assert.match(find("[data-test=review-form-add]")!.textContent!, /Ajouter|Add/);
  const field = find("textarea") as HTMLTextAreaElement;
  field.value = "Oui";
  field.dispatchEvent(new Event("input"));
  await tick();
  field.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", metaKey: true, bubbles: true, cancelable: true }));
  await tick();
  assert.deepEqual(emitted.add, [["Oui", []]]);
});
