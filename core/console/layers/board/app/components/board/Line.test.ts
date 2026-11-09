import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Line from "./Line.vue";

const card = (id: number, title: string, turn: number) => ({ card: { id, title, board: "flux" }, activity: { turn } });

test("the cards in line are listed with their place, each a link to its card", async () => {
  const { find, findAll } = await mount(Line, { cards: [card(4, "Une carte", 1), card(5, "Une autre", 2)] });
  const items = findAll("[data-test=board-line] li");
  assert.deepEqual(items.map((li) => li.querySelector(".num")!.textContent), ["n° 1", "n° 2"]);
  assert.equal(items[0]!.querySelector("a")!.getAttribute("href"), "/boards/flux/cards/4");
  assert.equal(find("[data-test=board-line-none]"), null);
});

test("an empty line says nothing waits", async () => {
  const { find } = await mount(Line, { cards: [] });
  assert.equal(find("[data-test=board-line-none]")!.textContent, "Rien n'attend.");
});
