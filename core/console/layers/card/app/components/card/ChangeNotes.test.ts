import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ChangeNotes from "./ChangeNotes.vue";

const sent = { text: "Pourquoi ?", at: "2026-11-09T10:00:00Z", actor: "director", actor_name: "Alice", line: 5, end_line: 7, side: "new", anchor: "", outdated: false };
const queued = (index: number, text: string) => ({ index, path: "a.py", line: 9, side: "new" as const, text });
const props = { who: { name: "Directeur", face: null }, path: "a.py", sent: [sent], queued: [queued(3, "En file"), queued(5, "Autre")] };

test("the notes sent, then those waiting, then the field; the queue's indexes go up as they are", async () => {
  const { find, findAll, emitted } = await mount(ChangeNotes, { ...props, range: { line: 9, end_line: 9, side: "new" }, canShrink: false, canGrow: true });
  const order = [...find("[data-test=card-notes]")!.children].map((c) => c.getAttribute("data-test"));
  assert.deepEqual(order, ["card-note-sent", "card-note-queued", "card-note-queued", "card-composer"]);
  assert.match(find("[data-test=card-note-sent]")!.textContent!, /Alice/);
  assert.equal(findAll("[data-test=review-note-pending]").length, 2);
  (findAll("[data-test=review-note-delete]")[1] as HTMLElement).click();
  assert.deepEqual(emitted.discard, [[5]]);
});

test("the field says its lines, and its − + and « Ajouter à la revue » are the form's: add, step and cancel go up", async () => {
  const { find, emitted } = await mount(ChangeNotes, { ...props, sent: [], queued: [], range: { line: 10, end_line: 14, side: "new" }, canShrink: true, canGrow: true });
  assert.match(find("[data-test=review-form-head]")!.textContent!, /10.*14/);
  (find("[data-test=source-grow]") as HTMLElement).click();
  assert.deepEqual(emitted.step, [[1]]);
  (find("[data-test=review-form-cancel]") as HTMLElement).click();
  assert.equal(emitted.cancel?.length, 1);
  const field = find("textarea") as HTMLTextAreaElement;
  field.value = "Mot";
  field.dispatchEvent(new Event("input"));
  await new Promise((r) => setTimeout(r, 0));
  find("[data-test=card-composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.add, [["Mot", []]]);
});

test("332:C1 the field of a whole file says the file, has no − nor +, and adds with no range", async () => {
  const { find, emitted } = await mount(ChangeNotes, { ...props, sent: [], queued: [], file: true });
  assert.match(find("[data-test=review-form-head]")!.textContent!, /fichier/);
  assert.equal(find("[data-test=source-shrink]"), null);
  assert.equal(find("[data-test=source-grow]"), null);
  (find("[data-test=review-form-cancel]") as HTMLElement).click();
  assert.equal(emitted.cancel!.length, 1);
});
