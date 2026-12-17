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
  assert.deepEqual(emitted.send, [["Un mot"]]);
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

test("560:C6 the single button is « Envoyer la revue (n) », with no « Envoyer et corriger »", async () => {
  const { find, emitted } = await mount(SeenSend, props);
  assert.equal(find("[data-test=card-buffer-send-back]"), null);
  find("[data-test=card-seen-form]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.send, [[""]]);
});

test("a failure keeps the summary", async () => {
  const { find, set } = await mount(SeenSend, props);
  const field = find("[data-test=card-seen-summary]") as HTMLTextAreaElement;
  field.value = "Bilan";
  field.dispatchEvent(new Event("input"));
  await set({ busy: true });
  await set({ busy: false, failure: "refusé" });
  assert.equal((find("[data-test=card-seen-summary]") as HTMLTextAreaElement).value, "Bilan");
});
