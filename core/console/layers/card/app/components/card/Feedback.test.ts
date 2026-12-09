import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount as mountWith } from "../../../../../test/mount.ts";
import type { CardFeedbackGroup } from "../../utils/cardFeedback.ts";
import Feedback from "./Feedback.vue";

/** The buffer leaves the review's send a slot: a stand-in fills it here (the region that does, with its own test, is FeedbackRegion). */
const mount = (component: Parameters<typeof mountWith>[0], p: Record<string, unknown> = {}) => mountWith(component, p, { finish: () => h("button", { "data-test": "review-finish" }, "Terminer la revue") });
const tick = () => new Promise((r) => setTimeout(r, 0));
const row = (index: number, item: object, flags: string[] = []) => ({ index, item: { artifact: 5, type: "framing", version: 1, text: "Pourquoi ?", ...item }, flags, sendable: !flags.includes("gone") && !flags.includes("pruned") });
const GROUPS = [
  { type: "framing", label: "Cadrage", version: 1, latest: 2, rows: [row(0, { line: 3, quote: "Le plan" }, ["newer"]), row(1, { text: "Boîte", box: "b1" })] },
  { type: "demo", label: "Démo", version: 1, latest: 1, rows: [row(2, { artifact: 9, text: "Capture", mark: "conform" }, ["pruned"])] },
] as unknown as CardFeedbackGroup[];
const click = async (el: Element) => { el.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true })); await tick(); };

test("the items are grouped by artifact version, each with its quote and its flags", async () => {
  const { findAll, unmount } = await mount(Feedback, { groups: GROUPS });
  assert.deepEqual(findAll("h4").map((h) => h.textContent), ["Cadrage · v1", "Démo · v1"]);
  assert.equal(findAll("[data-test=card-buffered]").length, 3);
  assert.equal(findAll("[data-test=note-anchor]")[0]!.textContent, "L3");   // where it aims, then the line quoted
  assert.equal(findAll("[data-test=note-quote]")[0]!.textContent, "Le plan");
  assert.match(findAll("[data-test=note-anchor]")[1]!.textContent!, /b1/);
  assert.deepEqual(findAll("[data-test=card-buffered-mark]").map((m) => m.getAttribute("data-flag")), ["newer", "pruned"]);
  assert.match(findAll("[data-test=card-buffered-mark]")[0]!.textContent!, /v1, plus la dernière/);
  unmount();
});

test("a buffered capture says its mark, with or without text", async () => {
  const { findAll, unmount } = await mount(Feedback, { groups: GROUPS });
  const notes = findAll("[data-test=card-buffered]");
  assert.equal(notes[2]!.getAttribute("data-kind"), "conform");
  assert.match(notes[2]!.querySelector("[data-test=note-text]")!.textContent!, /Capture/);
  assert.equal(notes[0]!.getAttribute("data-kind"), "comment");
  unmount();
});

test("once something waits, the `finish` slot is drawn at the foot of the buffer", async () => {
  const { find, unmount } = await mount(Feedback, { groups: GROUPS });
  assert.match(find("[data-test=review-finish]")!.textContent!, /Terminer la revue/);
  unmount();
});

test("an empty buffer explains the gesture and offers nothing to send", async () => {
  const { find, unmount } = await mount(Feedback, { groups: [] });
  assert.ok(find("[data-test=card-buffer-none]"));
  assert.equal(find("[data-test=review-finish]"), null);
  unmount();
});

test("an item is opened, discarded or reworded by its index", async () => {
  const { find, findAll, emitted, unmount } = await mount(Feedback, { groups: GROUPS });
  await click(findAll("[data-test=note-go]")[0]!);
  assert.equal((emitted.open![0]![0] as CardFeedbackGroup).type, "framing");
  await click(findAll("[data-test=note-delete]")[2]!);
  assert.deepEqual(emitted.discard, [[2]]);
  await click(findAll("[data-test=note-edit]")[1]!);
  find("[data-test=note-editing]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await tick();
  assert.deepEqual(emitted.amend, [[1, "Boîte", undefined]]);
  unmount();
});

test("a zone item says its side and place", async () => {
  const groups = [{ type: "screens", label: "Les écrans", version: 1, latest: 1, rows: [
    row(0, { artifact: 22, type: "screens", text: "Le bouton déborde", zone: { x: 0.34, y: 0.12, w: 0.24, h: 0.08 }, side: "after" }),
    row(1, { artifact: 21, type: "screens", text: "Le menu", zone: { x: 0.34, y: 0.12, w: 0, h: 0 }, side: "before" }),
  ] }] as unknown as CardFeedbackGroup[];
  const { findAll, unmount } = await mount(Feedback, { groups });
  assert.deepEqual(findAll("[data-test=note-anchor]").map((e) => e.textContent), ["après, zone 34–58 % × 12–20 %", "avant, point 34 % × 12 %"]);
  unmount();
});

test("a buffered mark says its kind, « Validée » or « Invalidée », with no words of its own", async () => {
  const groups = [{ type: "framing", label: "Cadrage", version: 1, latest: 1, rows: [row(0, { line: 3, quote: "Le plan", text: "", mark: "adjust" }), row(1, { text: "", mark: "conform" })] }] as unknown as CardFeedbackGroup[];
  const { findAll, unmount } = await mount(Feedback, { groups });
  assert.deepEqual(findAll("[data-test=note-kind]").map((e) => e.textContent), ["Invalidée", "Validée"]);
  assert.equal(findAll("[data-test=note-text]").length, 0);
  unmount();
});

test("415:C10 the cards follow the numbers of the text, and hovering one lights the passage", async () => {
  const groups = [{ type: "framing", label: "Cadrage", version: 1, latest: 1, rows: [row(0, { line: 9 }), row(1, { line: 2 })] }] as unknown as CardFeedbackGroup[];
  const { findAll, emitted, set, unmount } = await mount(Feedback, { groups, numbers: [2, 1], focus: 0 });
  assert.deepEqual(findAll("[data-test=note-n]").map((e) => e.textContent), ["1", "2"]);
  assert.deepEqual(findAll("[data-test=card-buffered]").map((e) => e.getAttribute("data-focus")), [null, "true"]);
  findAll("[data-test=card-buffered]")[0]!.dispatchEvent(new MouseEvent("mouseenter"));
  findAll("[data-test=card-buffered]")[0]!.dispatchEvent(new MouseEvent("mouseleave"));
  assert.deepEqual(emitted.focus, [[1], [null]]);
  await set({ focus: null });
  unmount();
});

test("415:T7 a card quotes the words selected, else the first line of the passage", async () => {
  const groups = [{ type: "framing", label: "Cadrage", version: 1, latest: 1, rows: [row(0, { line: 3, quote: "Le plan", excerpt: "plan de trois semaines" }), row(1, { line: 4, quote: "Le reste" })] }] as unknown as CardFeedbackGroup[];
  const { findAll, unmount } = await mount(Feedback, { groups });
  assert.deepEqual(findAll("[data-test=note-quote]").map((q) => q.textContent), ["plan de trois semaines", "Le reste"]);
  await unmount();
});

test("415:C11 a strike waiting is drawn as a Suppression card, and its Annuler discards its place in the buffer", async () => {
  const groups = [{ type: "framing", label: "Cadrage", version: 1, latest: 1, rows: [row(4, { line: 9, quote: "Le plan", excerpt: "plan", strike: true, text: "" })] }] as unknown as CardFeedbackGroup[];
  const { find, emitted } = await mount(Feedback, { groups });
  assert.equal(find("[data-test=note-kind]")!.textContent, "Suppression");
  assert.equal(find("[data-test=note-quote]")!.textContent, "plan");
  await click(find("[data-test=note-strike-cancel]")!);
  assert.deepEqual(emitted.discard, [[4]]);
});
