import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import WholeComment from "./WholeComment.vue";

const sent = { id: 1, text: "Plutôt bien.", at: "2026-11-09T10:00:00Z", actor: "director", actor_name: "director", mark: null, line: 0, anchor: "" };
const later = () => new Promise((r) => setTimeout(r, 0));
const type = async (find: (s: string) => Element | null, text: string) => {
  const field = find("[data-test=whole-composer] textarea") as HTMLTextAreaElement;
  field.value = text;
  field.dispatchEvent(new Event("input"));
  await later();
};

test("the button opens a field, and the comment is emitted once, then the field closes", async () => {
  const { find, emitted } = await mount(WholeComment, { name: "ecran.png" });
  assert.equal(find("[data-test=whole-composer]"), null);
  (find("[data-test=whole-open]") as HTMLElement).click();
  await later();
  assert.ok((find("[data-test=review-form-add]") as HTMLButtonElement).disabled, "nothing written: nothing to add to the review");
  await type(find, "Le contraste est faible.");
  find("[data-test=whole-composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await later();
  assert.deepEqual(emitted.add, [["Le contraste est faible.", []]]);
  assert.equal(find("[data-test=whole-composer]"), null);
});

test("the field arrives with the seed, a video's playing time", async () => {
  const { find } = await mount(WholeComment, { name: "demo.mp4", seed: "à 1:23 : " });
  (find("[data-test=whole-open]") as HTMLElement).click();
  await later();
  assert.equal((find("[data-test=whole-composer] textarea") as HTMLTextAreaElement).value, "à 1:23 : ");
});

test("the comments already sent and those queued are told under the button", async () => {
  const { findAll } = await mount(WholeComment, { name: "ecran.png", sent: [sent], queued: [{ text: "Et le mobile ?", index: 0 }] });
  assert.match(findAll("[data-test=whole-sent]")[0]!.textContent!, /Plutôt bien\./);
  assert.match(findAll("[data-test=whole-queued]")[0]!.textContent!, /Et le mobile \?/);
});

test("a pending comment on the whole is deleted or edited in place, by its place in the buffer", async () => {
  const { find, emitted } = await mount(WholeComment, { name: "ecran.png", queued: [{ text: "Et le mobile ?", index: 4 }], who: { name: "jc", face: null } });
  assert.match(find("[data-test=whole-queued]")!.textContent!, /jcEn attente/);
  (find("[data-test=review-note-delete]") as HTMLElement).click();
  await later();
  assert.deepEqual(emitted.discard, [[4]]);
});
