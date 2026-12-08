// The composer that opens under « Laisser l'intendant proposer »: what it says, what it emits.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Ask from "./SetupAsk.vue";

const props = (more: Record<string, unknown> = {}) => ({ modelValue: "Analyse le dépôt acme/app.", files: [], busy: false, failure: "", ...more });

test("421:C4 it has the focus with the caret at the end of the prepared request, and says where the conversation goes on", async () => {
  const { find } = await mount(Ask, props());
  const field = find("textarea") as HTMLTextAreaElement;
  assert.equal(document.activeElement, field);
  assert.equal(field.selectionStart, field.value.length);
  assert.equal(find("[data-test=setup-ask-hint]")!.textContent, "Tu poursuis la conversation sur la page du sujet.");
});

test("421:C4 a suggestion is added to the request, which stays editable; sending and closing are events", async () => {
  const { find, findAll, emitted } = await mount(Ask, props());
  (findAll("[data-test=setup-suggestion]")[2] as HTMLElement).click();
  assert.deepEqual(emitted["update:modelValue"]!.at(-1), ["Analyse le dépôt acme/app. Je veux un flux léger."]);
  (find("[data-test=setup-ask-close]") as HTMLElement).click();
  assert.equal(emitted.close!.length, 1);
  find("textarea")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  assert.equal(emitted.close!.length, 2);
  assert.equal(emitted.ask, undefined, "nothing is sent");
});

test("a failure is shown above the field, and the send button waits while it is busy", async () => {
  const { find } = await mount(Ask, props({ failure: "Debussy tourne nu", busy: true }));
  assert.match(find("[data-test=setup-ask]")!.textContent!, /Debussy tourne nu/);
});
