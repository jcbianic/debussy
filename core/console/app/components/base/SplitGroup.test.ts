import { test } from "node:test";
import assert from "node:assert/strict";
import { defineComponent, h } from "vue";
import { mount } from "../../../test/mount.ts";
import type { CardSplit, SplitGroup as Group } from "../../utils/split.ts";
import type { PlacedCard } from "../../utils/tile.ts";
import SplitGroup from "./SplitGroup.vue";

const card = (id: number): PlacedCard => ({ card: { id, title: `Carte ${id}`, board: "flux" }, activity: {}, moves: [], awaited: [], waiting: [], outcome: "" }) as unknown as PlacedCard;
const split = (more: Partial<CardSplit> = {}): CardSplit => ({ parent: 40, title: "Graphe de cartes", cards: [], done: 1, total: 4, waiting: 0, columns: ["a", "b"], ...more });
const group = (ids: number[], more: Partial<Group> = {}): Group => ({ parent: 40, here: ids.filter((i) => i !== 40).length, cards: ids.map(card), ...more });
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();
/** The page draws each card of the group in the slot: here, as its number. */
const mountGroup = (g: Group, more = {}) => mount(defineComponent({
  render: () => h(SplitGroup, { group: g, split: split(), to: "/boards/flux/cards/40", tone: "family", ...more }, { default: (p: { placed: PlacedCard }) => h("i", { "data-test": "slot-card" }, String(p.placed.card.id)) }),
}));

test("the halo says how many of the split's sub-cards stand in the column", async () => {
  const { find } = await mountGroup(group([41, 42]));
  assert.equal(text(find("[data-test=split-here]")), "2 sur 4 ici");
  assert.equal(text(find("[data-test=split-group-parent]")), "n° 40");
});

test("the halo has the colour of its split's row", async () => {
  const { find } = await mountGroup(group([41]), { tone: "family-2" });
  assert.equal(find("[data-test=split-group]")!.getAttribute("data-tone"), "family-2");
});

test("the parent card comes first, in the slot, then the sub-cards in the order given, and no ghost", async () => {
  const { findAll, find } = await mountGroup(group([40, 41, 42]));
  assert.deepEqual(findAll("[data-test=slot-card]").map(text), ["40", "41", "42"]);
  assert.equal(find("[data-test=split-ghost]"), null);
  assert.equal(text(find("[data-test=split-here]")), "2 sur 4 ici");   // the parent card is not counted among the sub-cards
});

test("where the parent card is not, her ghost stands in her place: her title, how many ended, a link to her page", async () => {
  const { find, findAll } = await mountGroup(group([41, 42]));
  const ghost = find("[data-test=split-ghost]")!;
  assert.equal(ghost.getAttribute("href"), "/boards/flux/cards/40");
  assert.equal(text(ghost.querySelector(".splitgroup__ghost-label")), "Carte mère n° 40");   // no title cut short: it is in the band above
  assert.equal(ghost.getAttribute("title"), "Graphe de cartes");
  assert.equal(ghost.getAttribute("aria-label"), "Carte mère n° 40 : Graphe de cartes, 1 terminée sur 4");
  assert.equal(text(ghost.querySelector("[data-test=split-ghost-count]")), "1/4");
  assert.deepEqual(findAll("[data-test=slot-card]").map(text), ["41", "42"]);
});

test("a split the page does not know still draws, with the group's own count", async () => {
  const { find } = await mountGroup(group([41, 42]), { split: undefined });
  assert.equal(text(find("[data-test=split-here]")), "2 sur 2 ici");
  assert.equal(find("[data-test=split-ghost]")!.getAttribute("href"), "/boards/flux/cards/40");
  assert.equal(find("[data-test=split-ghost]")!.getAttribute("aria-label"), "Carte mère n° 40");
});
