import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import type { CardSplit } from "../../utils/split.ts";
import SplitBand from "./SplitBand.vue";

const sub = (id: number, word: string, outcome = ""): CardSplit["cards"][number] => ({ id, title: `Sous-carte ${id}`, state: "", column: "", outcome, word }) as CardSplit["cards"][number];
const split = (more: Partial<CardSplit> = {}): CardSplit => ({
  parent: 40, title: "Graphe de cartes", cards: [sub(41, "done", "success"), sub(42, "running"), sub(43, "running")], done: 1, total: 3, waiting: 0, columns: ["a", "b"], ...more,
});
const props = (more = {}) => ({ split: split(), to: "/boards/flux/cards/40", tone: "family", ...more });
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();

test("the band names the parent card, links her title to her page and counts what ended", async () => {
  const { find } = await mount(SplitBand, props());
  assert.equal(text(find("[data-test=split-tag]")), "Carte mère 40");
  assert.equal(text(find("[data-test=split-title]")), "Graphe de cartes");
  assert.equal(find("[data-test=split-title]")!.getAttribute("href"), "/boards/flux/cards/40");
  assert.equal(text(find("[data-test=split-count]")), "1/3");
  assert.equal(find("[data-test=split-count]")!.getAttribute("aria-label"), "1 terminée sur 3");
  assert.equal(find("[data-test=split-bar]")!.querySelectorAll("[data-test=split-box]").length, 3);
});

test("the count is in the plural from two ended", async () => {
  const { find } = await mount(SplitBand, props({ split: split({ done: 2 }) }));
  assert.equal(text(find("[data-test=split-count]")), "2/3");
  assert.equal(find("[data-test=split-count]")!.getAttribute("aria-label"), "2 terminées sur 3");
});

test("the pill shows only when a sub-card waits for the Director, and agrees with their number", async () => {
  const { find, set } = await mount(SplitBand, props());
  assert.equal(find("[data-test=split-waiting]"), null);
  await set({ split: split({ waiting: 1 }) });
  assert.equal(text(find("[data-test=split-waiting]")), "1 vous attend");
  await set({ split: split({ waiting: 2 }) });
  assert.equal(text(find("[data-test=split-waiting]")), "2 vous attendent");
});

test("its colour is the tone it is given, and its frame is always closed", async () => {
  const { find } = await mount(SplitBand, props({ tone: "family-2", open: true }));
  const band = find("[data-test=split-band]")!;
  assert.equal(band.getAttribute("data-tone"), "family-2");
  assert.equal(band.hasAttribute("data-open"), false);
});

test("its fold is a native button that names the action and the mother, says whether her sub-cards are open, and emits `fold` on a click", async () => {
  const { find, set, emitted } = await mount(SplitBand, props({ folded: false }));
  const button = find("[data-test=split-fold]") as HTMLButtonElement;
  assert.equal(button.tagName, "BUTTON");
  assert.equal(button.getAttribute("type"), "button");
  assert.equal(button.getAttribute("aria-label"), "Replier les sous-cartes de la carte mère 40");
  assert.equal(button.getAttribute("title"), "Replier les sous-cartes de la carte mère 40");
  assert.equal(button.getAttribute("aria-expanded"), "true");
  assert.equal(text(button.querySelector("[aria-hidden=true]")), "Replier");
  button.click();
  assert.equal(emitted.fold!.length, 1);
  await set({ folded: true });
  assert.equal(find("[data-test=split-fold]")!.getAttribute("aria-label"), "Déplier les sous-cartes de la carte mère 40");
  assert.equal(find("[data-test=split-fold]")!.getAttribute("aria-expanded"), "false");
  assert.equal(text(find("[data-test=split-fold]")!.querySelector("[aria-hidden=true]")), "Déplier");
});

test("the fold button follows the title link in the band", async () => {
  const { find } = await mount(SplitBand, props());
  assert.equal(find("[data-test=split-title]")!.nextElementSibling, find("[data-test=split-fold]"));
});
