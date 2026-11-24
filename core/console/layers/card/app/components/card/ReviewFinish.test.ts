import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ReviewFinish from "./ReviewFinish.vue";

const tick = () => new Promise((r) => setTimeout(r, 0));

test("« Terminer la revue (n) » counts what goes, and its popover says to whom and sends the summary", async () => {
  const { find, emitted } = await mount(ReviewFinish, { count: 3, to: "Vivaldi" });
  assert.match(find("[data-test=review-finish]")!.textContent!, /Terminer la revue/);
  assert.equal(find("[data-test=review-finish-count]")!.textContent, "3");
  assert.equal(find(".card-review-pop__lead")!.textContent, "3 commentaires en attente, envoyés ensemble à Vivaldi.");
  find("[data-test=review-finish-pop]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await tick();
  assert.deepEqual(emitted.send, [[""]], "a review goes without a summary too");
});

test("one comment is said in the singular; nothing to send, the button is off; a refusal is said in the popover", async () => {
  const one = await mount(ReviewFinish, { count: 1, to: "" });
  assert.equal(one.find(".card-review-pop__lead")!.textContent, "1 commentaire en attente.");
  const none = await mount(ReviewFinish, { count: 0, to: "", failure: "refusé" });
  assert.ok((none.find("[data-test=review-finish]") as HTMLButtonElement).disabled);
  assert.match(none.find("[data-test=review-finish-pop]")!.textContent!, /refusé/);
});
