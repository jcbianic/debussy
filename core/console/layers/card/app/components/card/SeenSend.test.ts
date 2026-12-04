import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import SeenSend from "./SeenSend.vue";

const props = { count: 1, to: "Vivaldi", busy: false, failure: "" };

test("the summary field and « Envoyer la revue » send through `send(summary)`, the summary trimmed", async () => {
  const { find, emitted } = await mount(SeenSend, props);
  const field = find("[data-test=card-seen-summary]") as HTMLTextAreaElement;
  field.value = " Un mot ";
  field.dispatchEvent(new Event("input"));
  await Promise.resolve();
  assert.match(find("[data-test=card-seen-send]")!.textContent!, /Envoyer la revue\s*1/);
  find("[data-test=card-seen-form]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.send, [["Un mot", false]]);
});

test("it says whom the review is for, and nobody when there is no one", async () => {
  const { find, set } = await mount(SeenSend, props);
  assert.match(find(".card-seen__foot")!.textContent!, /Vivaldi/);
  await set({ to: "" });
  assert.doesNotMatch(find(".card-seen__foot")!.textContent!, /Vivaldi/);
});

test("the button is busy while it sends, and the summary is emptied once it went", async () => {
  const { find, set } = await mount(SeenSend, props);
  const field = find("[data-test=card-seen-summary]") as HTMLTextAreaElement;
  field.value = "Bilan";
  field.dispatchEvent(new Event("input"));
  await set({ busy: true });
  assert.ok((find("[data-test=card-seen-send]") as HTMLButtonElement).disabled);
  await set({ busy: false });
  assert.equal((find("[data-test=card-seen-summary]") as HTMLTextAreaElement).value, "");
});

test("349:C1 given a way back, « Tout vu » offers « Envoyer et corriger » (Enter) and « Envoyer seulement »", async () => {
  const { find, emitted } = await mount(SeenSend, { ...props, back: "Corriger", decision: "Validation" });
  assert.equal(find("[data-test=card-buffer-send-back]")!.textContent!.trim(), "Envoyer et corriger");
  assert.equal(find("[data-test=card-seen-send]")!.textContent!.trim(), "Envoyer seulement");
  assert.match(find("[data-test=card-seen-back]")!.textContent!, /Validation : Corriger/);
  find("[data-test=card-seen-form]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  (find("[data-test=card-seen-send]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.send, [["", true], ["", false]]);
});

test("349:C5 given no way back, the single button stays « Envoyer la revue (n) » and sends without it", async () => {
  const { find, emitted } = await mount(SeenSend, props);
  assert.equal(find("[data-test=card-buffer-send-back]"), null);
  find("[data-test=card-seen-form]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.send, [[""+"", false]]);
});

test("a refusal STALE keeps the summary, as a failure does", async () => {
  const { find, set } = await mount(SeenSend, props);
  const field = find("[data-test=card-seen-summary]") as HTMLTextAreaElement;
  field.value = "Bilan";
  field.dispatchEvent(new Event("input"));
  await set({ busy: true });
  await set({ busy: false, stale: { line: {}, from: 1, to: 2, choice: {} } });
  assert.equal((find("[data-test=card-seen-summary]") as HTMLTextAreaElement).value, "Bilan");
});
