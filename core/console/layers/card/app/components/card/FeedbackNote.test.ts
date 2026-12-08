import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import FeedbackNote from "./FeedbackNote.vue";

const tick = () => new Promise((r) => setTimeout(r, 0));
const base = { n: 2, anchor: "L5–7", quote: "Le plan tient", text: "Pourquoi ?" };

test("415:C10 a card says number, kind, anchor, quote and text", async () => {
  const { find, set } = await mount(FeedbackNote, base);
  assert.equal(find("[data-test=note-n]")!.textContent, "2");
  assert.equal(find("[data-test=card-buffered]")!.getAttribute("data-kind"), "comment");
  assert.equal(find("[data-test=note-kind]")!.textContent, "Commentaire");
  assert.equal(find("[data-test=note-anchor]")!.textContent, "L5–7");
  assert.equal(find("[data-test=note-quote]")!.textContent, "Le plan tient");
  assert.equal(find("[data-test=note-text]")!.textContent, "Pourquoi ?");
  await set({ mark: "conform" });
  assert.equal(find("[data-test=card-buffered]")!.getAttribute("data-kind"), "conform");
  assert.equal(find("[data-test=note-kind]")!.textContent, "Validée");
  await set({ mark: "adjust" });
  assert.equal(find("[data-test=note-kind]")!.textContent, "Invalidée");
});

test("415:C10 the pencil amends, the trash discards", async () => {
  const { find, emitted } = await mount(FeedbackNote, base);
  (find("[data-test=note-edit]") as HTMLElement).click();
  await tick();
  const field = find("[data-test=note-editing] textarea") as HTMLTextAreaElement;
  assert.equal(field.value, "Pourquoi ?");
  field.value = "Et alors ?";
  field.dispatchEvent(new Event("input"));
  await tick();
  find("[data-test=note-editing]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await tick();
  assert.deepEqual(emitted.amend, [["Et alors ?", undefined]]);
  (find("[data-test=note-delete]") as HTMLElement).click();
  assert.deepEqual(emitted.discard, [[]]);
});

test("415:C10 hovering a card says so, and a click on it asks to go to its passage", async () => {
  const { find, emitted } = await mount(FeedbackNote, { ...base, focused: true });
  const card = find("[data-test=card-buffered]")!;
  assert.equal(card.getAttribute("data-focus"), "true");
  card.dispatchEvent(new MouseEvent("mouseenter"));
  card.dispatchEvent(new MouseEvent("mouseleave"));
  assert.deepEqual(emitted.hover, [[true], [false]]);
  (find("[data-test=note-go]") as HTMLElement).click();
  assert.deepEqual(emitted.go, [[]]);
});
