import { test } from "node:test";
import assert from "node:assert/strict";
import { defineComponent, h } from "vue";
import { mount } from "../../../test/mount.ts";
import type { SplitGroup as Group } from "../../utils/split.ts";
import type { PlacedCard } from "../../utils/tile.ts";
import SplitGroup from "./SplitGroup.vue";

const card = (id: number): PlacedCard => ({ card: { id, title: `Carte ${id}`, board: "flux" }, activity: {}, moves: [], awaited: [], waiting: [], outcome: "" }) as unknown as PlacedCard;
const group = (ids: number[]): Group => ({ parent: 40, here: ids.filter((i) => i !== 40).length, cards: ids.map(card) });
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();
const mountGroup = (g: Group, more = {}) => mount(defineComponent({
  render: () => h(SplitGroup, { group: g, total: 4, tone: "family", ...more }, { default: (p: { placed: PlacedCard }) => h("i", { "data-test": "slot-card" }, String(p.placed.card.id)) }),
}));

test("the halo has the colour of its split's row", async () => {
  const { find } = await mountGroup(group([41]), { tone: "family-2" });
  assert.equal(find("[data-test=split-group]")!.getAttribute("data-tone"), "family-2");
});

test("the halo draws its cards alone, the parent card first: no head « k sur M ici », no ghost of a mother who stands elsewhere, since the band says her once", async () => {
  const here = await mountGroup(group([41, 40, 42]));
  assert.deepEqual(here.findAll("[data-test=slot-card]").map(text), ["40", "41", "42"]);
  const elsewhere = await mountGroup(group([41, 42]));
  assert.deepEqual(elsewhere.findAll("[data-test=slot-card]").map(text), ["41", "42"]);
  assert.equal(text(elsewhere.find("[data-test=split-group]")), "4142");
  assert.equal(elsewhere.find("[data-test=split-group] a"), null);
});

test("the halo says to a reader that does not see it whose family it is, and how many of it stand here", async () => {
  assert.equal((await mountGroup(group([41, 42]))).find("[data-test=split-group]")!.getAttribute("aria-label"), "Carte mère 40 : 2 sur 4 dans cette colonne");
  assert.equal((await mountGroup(group([41, 42]), { total: undefined })).find("[data-test=split-group]")!.getAttribute("aria-label"), "Carte mère 40 : 2 sur 2 dans cette colonne");
});
