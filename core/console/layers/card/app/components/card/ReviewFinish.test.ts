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

test("with nothing said yet « Terminer la revue » is neutral; it takes its colour with the first comment (UX 44)", async () => {
  const { find, set } = await mount(ReviewFinish, { count: 0, to: "" });
  const tone = () => find("[data-test=review-finish]")!.getAttribute("color");
  assert.equal(tone(), "neutral");
  await set({ count: 1 });
  assert.equal(tone(), "success");
});

test("one comment is said in the singular; nothing to send, the button is off; a refusal is said in the popover", async () => {
  const one = await mount(ReviewFinish, { count: 1, to: "" });
  assert.equal(one.find(".card-review-pop__lead")!.textContent, "1 commentaire en attente.");
  const none = await mount(ReviewFinish, { count: 0, to: "", failure: "refusé" });
  assert.ok((none.find("[data-test=review-finish]") as HTMLButtonElement).disabled);
  assert.match(none.find("[data-test=review-finish-pop]")!.textContent!, /refusé/);
});

test("560:C6 without a verdict to wait for, the window offers one button « Envoyer la revue », and no « Envoyer et corriger »", async () => {
  const { find, emitted } = await mount(ReviewFinish, { count: 1, to: "" });
  assert.equal(find("[data-test=card-buffer-send-back]"), null);
  assert.doesNotMatch(find("[data-test=review-finish-pop]")!.textContent!, /Envoyer et|seulement/);
  assert.equal(find("[data-test=card-buffer-send]")!.textContent!.trim(), "Envoyer la revue");
  find("[data-test=review-finish-pop]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await tick();
  assert.deepEqual(emitted.send, [[""]]);
});

test("415:C11 what the handler will read lists each item's place and the words that go, « Supprimer “…” » on its line", async () => {
  const { find, findAll } = await mount(ReviewFinish, { count: 2, to: "Vivaldi", reads: [{ anchor: "L43", text: "Supprimer “trois choses”." }, { anchor: "L5", text: "à revoir" }] });
  assert.equal(find("[data-test=review-finish-reads-title]")!.textContent, "Ce que Vivaldi lira");
  assert.deepEqual(findAll("[data-test=review-finish-read]").map((r) => r.textContent!.replace(/\s+/g, " ").trim()), ["L43 Supprimer “trois choses”.", "L5 à revoir"]);
  const none = await mount(ReviewFinish, { count: 1, to: "Vivaldi" });
  assert.equal(none.find("[data-test=review-finish-reads]"), null, "no list without the items");
});
