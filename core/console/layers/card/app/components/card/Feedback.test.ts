import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardFeedbackGroup } from "../../utils/cardFeedback.ts";
import Feedback from "./Feedback.vue";

const tick = () => new Promise((r) => setTimeout(r, 0));
const row = (index: number, item: object, flags: string[] = []) => ({ index, item: { artifact: 5, type: "framing", version: 1, text: "Pourquoi ?", ...item }, flags, sendable: !flags.includes("gone") && !flags.includes("pruned") });
const GROUPS = [
  { type: "framing", label: "Cadrage", version: 1, latest: 2, rows: [row(0, { line: 3, quote: "Le plan" }, ["newer"]), row(1, { text: "Boîte", box: "b1" })] },
  { type: "demo", label: "Démo", version: 1, latest: 1, rows: [row(2, { artifact: 9, text: "Capture", mark: "conform" }, ["pruned"])] },
] as unknown as CardFeedbackGroup[];
const click = async (el: Element) => { el.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true })); await tick(); };

test("the items are grouped by artifact version, each with its quote and its flags", async () => {
  const { findAll, unmount } = await mount(Feedback, { groups: GROUPS, to: "Vivaldi" });
  assert.deepEqual(findAll("h4").map((h) => h.textContent), ["Cadrage · v1", "Démo · v1"]);
  assert.equal(findAll("[data-test=card-buffered]").length, 3);
  assert.equal(findAll("[data-test=card-buffered-quote] .card-buffer__at")[0]!.textContent, "L3");   // where it aims, then the line quoted
  assert.equal(findAll("[data-test=card-buffered-quote] q")[0]!.textContent, "Le plan");
  assert.match(findAll("[data-test=card-buffered-quote]")[1]!.textContent!, /b1/);
  assert.deepEqual(findAll("[data-test=card-buffered-mark]").map((m) => m.getAttribute("data-flag")), ["newer", "pruned"]);
  assert.match(findAll("[data-test=card-buffered-mark]")[0]!.textContent!, /v1, plus la dernière/);
  unmount();
});

test("a buffered capture says its mark, with or without text", async () => {
  const { findAll, unmount } = await mount(Feedback, { groups: GROUPS, to: "Vivaldi" });
  const notes = findAll("[data-test=card-buffered]");
  assert.equal(notes[2]!.querySelector(".card-thread__mark")!.getAttribute("data-mark"), "conform");
  assert.match(notes[2]!.querySelector(".card-thread__text")!.textContent!, /conforme · Capture/);
  assert.equal(notes[0]!.querySelector(".card-thread__mark"), null);
  unmount();
});

test("« Terminer la revue (n) » counts what is sent, not what is marked out; its popover names whom it is for and sends the summary", async () => {
  const { find, emitted, unmount } = await mount(Feedback, { groups: GROUPS, to: "Vivaldi" });
  assert.equal(find("[data-test=review-finish-count]")!.textContent, "2");
  assert.match(find("[data-test=review-finish]")!.textContent!, /Terminer la revue/);
  assert.equal(find("[data-test=review-finish-pop] .card-review-pop__lead")!.textContent, "2 commentaires en attente, envoyés ensemble à Vivaldi.");
  const field = find("[data-test=review-finish-pop] textarea") as HTMLTextAreaElement;
  field.value = "  Bien, deux points.  ";
  field.dispatchEvent(new Event("input"));
  await tick();
  find("[data-test=review-finish-pop]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await tick();
  assert.deepEqual(emitted.send, [["Bien, deux points."]]);
  unmount();
});

test("with nobody to name, the popover only counts", async () => {
  const { find, unmount } = await mount(Feedback, { groups: GROUPS, to: "" });
  assert.equal(find("[data-test=review-finish-pop] .card-review-pop__lead")!.textContent, "2 commentaires en attente, envoyés ensemble.");
  unmount();
});

test("an empty buffer explains the gesture and offers nothing to send", async () => {
  const { find, unmount } = await mount(Feedback, { groups: [], to: "Vivaldi" });
  assert.ok(find("[data-test=card-buffer-none]"));
  assert.equal(find("[data-test=review-finish]"), null);
  unmount();
});

test("an item is opened, discarded or reworded by its index; a refusal is said", async () => {
  const { find, findAll, emitted, unmount } = await mount(Feedback, { groups: GROUPS, to: "Vivaldi", failure: "ligne 9 hors du fichier" });
  assert.match(find("[data-test=card-buffer]")!.textContent!, /ligne 9/);
  await click(findAll("[data-test=card-buffered-quote]")[0]!);
  assert.equal((emitted.open![0]![0] as CardFeedbackGroup).type, "framing");
  assert.equal(findAll("[data-test=card-buffered] [data-test=review-note-pending]").length, 3, "each waits, « En attente »");
  await click(findAll("[data-test=review-note-delete]")[2]!);
  assert.deepEqual(emitted.discard, [[2]]);
  await click(findAll("[data-test=review-note-edit]")[1]!);
  find("[data-test=review-note-editing]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await tick();
  assert.deepEqual(emitted.amend, [[1, "Boîte", undefined]]);
  unmount();
});

test("a zone item says its side and place", async () => {
  const groups = [{ type: "screens", label: "Les écrans", version: 1, latest: 1, rows: [
    row(0, { artifact: 22, type: "screens", text: "Le bouton déborde", zone: { x: 0.34, y: 0.12, w: 0.24, h: 0.08 }, side: "after" }),
    row(1, { artifact: 21, type: "screens", text: "Le menu", zone: { x: 0.34, y: 0.12, w: 0, h: 0 }, side: "before" }),
  ] }] as unknown as CardFeedbackGroup[];
  const { findAll, unmount } = await mount(Feedback, { groups, to: "Vivaldi" });
  assert.deepEqual(findAll("[data-test=card-buffered-quote] .card-buffer__at").map((e) => e.textContent), ["après, zone 34–58 % × 12–20 %", "avant, point 34 % × 12 %"]);
  unmount();
});

test("a buffered mark on a line says « invalidée », one on a capture « à ajuster »", async () => {
  const groups = [{ type: "framing", label: "Cadrage", version: 1, latest: 1, rows: [row(0, { line: 3, quote: "Le plan", text: "", mark: "adjust" }), row(1, { text: "", mark: "adjust" })] }] as unknown as CardFeedbackGroup[];
  const { findAll, unmount } = await mount(Feedback, { groups, to: "Vivaldi" });
  const notes = findAll("[data-test=card-buffered] .card-thread__text");
  assert.equal(notes[0]!.textContent!.trim(), "invalidée");
  assert.equal(notes[1]!.textContent!.trim(), "à ajuster");
  unmount();
});
