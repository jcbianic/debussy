import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ReviewNote from "./ReviewNote.vue";

const tick = () => new Promise((r) => setTimeout(r, 0));
const JC = { name: "jc", face: null };

test("a pending comment says who wrote it, « En attente », its lines when several, its text and its files, and offers its menu", async () => {
  const { find } = await mount(ReviewNote, { who: JC, text: "Préciser.", pending: true, span: "Commentaire sur les lignes 3 à 5", files: ["plan.png"] });
  assert.equal(find(".card-thread__face")!.textContent, "J");
  assert.equal(find("[data-test=review-note-pending]")!.textContent, "En attente");
  assert.equal(find("[data-test=review-note-span]")!.textContent, "Commentaire sur les lignes 3 à 5");
  assert.equal(find(".card-thread__text")!.textContent!.trim(), "Préciser.");
  assert.match(find("[data-test=review-note-files]")!.textContent!, /plan\.png/);
  assert.ok(find("[data-test=review-note-menu]"));
});

test("a sent comment says when, and has no menu", async () => {
  const { find } = await mount(ReviewNote, { who: { name: "director", face: null }, text: "Vu.", at: "09/11 11:00" });
  assert.equal(find("[data-test=review-note-pending]"), null);
  assert.equal(find(".card-thread__at")!.textContent, "09/11 11:00");
  assert.equal(find("[data-test=review-note-menu]"), null);
});

test("« Modifier » edits it in place: the new text is emitted, its files kept when none is chosen; Échap or « Annuler » leave it", async () => {
  const { find, emitted } = await mount(ReviewNote, { who: JC, text: "Avant.", pending: true });
  (find("[data-test=review-note-edit]") as HTMLElement).click();
  await tick();
  const field = find("[data-test=review-note-editing] textarea") as HTMLTextAreaElement;
  assert.equal(field.value, "Avant.");
  (find("[data-test=review-note-cancel]") as HTMLElement).click();
  await tick();
  assert.equal(find("[data-test=review-note-editing]"), null);
  (find("[data-test=review-note-edit]") as HTMLElement).click();
  await tick();
  const again = find("[data-test=review-note-editing] textarea") as HTMLTextAreaElement;
  again.value = "Après.";
  again.dispatchEvent(new Event("input"));
  await tick();
  find("[data-test=review-note-editing]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await tick();
  assert.deepEqual(emitted.amend, [["Après.", undefined]]);
});

test("« Supprimer » emits the deletion", async () => {
  const { find, emitted } = await mount(ReviewNote, { who: JC, text: "À jeter.", pending: true });
  (find("[data-test=review-note-delete]") as HTMLElement).click();
  await tick();
  assert.deepEqual(emitted.discard, [[]]);
});

test("a mark is said with its icon before the text, and a text-less one says the mark alone", async () => {
  const { find, set } = await mount(ReviewNote, { who: JC, text: "Trop sombre.", mark: "adjust", pending: true });
  assert.equal(find(".card-thread__mark")!.getAttribute("data-mark"), "adjust");
  assert.equal(find(".card-thread__text")!.textContent!.replace(/\s+/g, " ").trim(), "à ajuster · Trop sombre.");
  await set({ text: "", mark: "conform" });
  assert.equal(find(".card-thread__text")!.textContent!.trim(), "conforme");
  assert.equal(find(".card-thread__mark")!.getAttribute("data-mark"), "conform");
});

test("all the text of a comment that carries a mark can be removed by editing it; one with no mark needs a text", async () => {
  const { find, emitted, set } = await mount(ReviewNote, { who: JC, text: "Avant.", mark: "conform", pending: true });
  (find("[data-test=review-note-edit]") as HTMLElement).click();
  await tick();
  const field = find("[data-test=review-note-editing] textarea") as HTMLTextAreaElement;
  field.value = "";
  field.dispatchEvent(new Event("input"));
  await tick();
  assert.equal((find("[data-test=review-note-save]") as HTMLButtonElement).disabled, false);
  (find("[data-test=review-note-save]") as HTMLElement).click();
  await tick();
  assert.deepEqual(emitted.amend, [["", undefined]]);
  await set({ mark: undefined, text: "Autre." });
  (find("[data-test=review-note-edit]") as HTMLElement).click();
  await tick();
  const bare = find("[data-test=review-note-editing] textarea") as HTMLTextAreaElement;
  bare.value = "";
  bare.dispatchEvent(new Event("input"));
  await tick();
  assert.equal((find("[data-test=review-note-save]") as HTMLButtonElement).disabled, true);
});

test("a mark on a line reads « validée » / « invalidée », a mark on a capture « conforme » / « à ajuster »", async () => {
  const { find, set } = await mount(ReviewNote, { who: JC, text: "", mark: "adjust", line: true, pending: true });
  assert.equal(find(".card-thread__text")!.textContent!.trim(), "invalidée");
  await set({ mark: "conform" });
  assert.equal(find(".card-thread__text")!.textContent!.trim(), "validée");
  await set({ line: false });
  assert.equal(find(".card-thread__text")!.textContent!.trim(), "conforme");
  await set({ mark: "adjust" });
  assert.equal(find(".card-thread__text")!.textContent!.trim(), "à ajuster");
});

test("537 `n` and `kind` draw a tinted numbered badge, `readonly` takes the menu away, `struck` shows the words struck", async () => {
  const { find } = await mount(ReviewNote, { who: JC, text: "Préciser.", pending: true, n: 3, kind: "strike", readonly: true, struck: "ces mots" });
  assert.equal(find("[data-test=review-note-n]")!.textContent!.trim(), "3");
  assert.equal(find("[data-test=review-note-n]")!.getAttribute("data-kind"), "strike");
  assert.equal(find("[data-test=review-note-menu]"), null);
  assert.equal(find("[data-test=review-note-struck]")!.textContent!.trim(), "ces mots");
  const plain = await mount(ReviewNote, { who: JC, text: "Préciser.", pending: true });
  assert.equal(plain.find("[data-test=review-note-n]"), null);
  assert.ok(plain.find("[data-test=review-note-menu]"), "the default keeps its menu");
});
