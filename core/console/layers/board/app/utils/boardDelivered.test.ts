import { test } from "node:test";
import assert from "node:assert/strict";
import { deliveredShape, deliveredShapeQuery, deliveredTiles, type BoardDelivered } from "./boardDelivered.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const card = (id: number, theme: string) => ({ id, title: `Carte ${id}`, theme, type: "work", type_label: "Travail", state: "done", state_label: "Livrée", delivered_at: `2026-11-${10 + id}T12:00:00Z`, archived: false, parent: 0, asked_from: "" });
const view = (themes: [string, number][], cards: BoardDelivered["cards"] = []): BoardDelivered => ({
  board: "flux", board_name: "Flux", total: themes.reduce((n, [, c]) => n + c, 0), themes: themes.map(([theme, cards]) => ({ theme, cards })), cards, parents: [],
});

test("the tiles come in the order the domain gave, each with its name and its count, the cards with no theme under « Sans thème »", () => {
  const tiles = deliveredTiles(view([["La conversation", 2], ["Le quota", 1], ["", 3]]), FR_TONGUE);
  assert.deepEqual(tiles.map((t) => [t.theme, t.name, t.count]), [["La conversation", "La conversation", 2], ["Le quota", "Le quota", 1], ["", "Sans thème", 3]]);
});

test("each tile holds the cards of its theme, as the domain ordered them", () => {
  const cards = [card(4, "B"), card(3, ""), card(2, "A"), card(1, "B")];
  const tiles = deliveredTiles(view([["B", 2], ["A", 1], ["", 1]], cards), FR_TONGUE);
  assert.deepEqual(tiles.map((t) => t.cards.map((c) => c.id)), [[4, 1], [2], [3]]);
});

test("the eight tints of the skin go to the named themes in order, then the neutral; « Sans thème » is neutral", () => {
  const themes: [string, number][] = Array.from({ length: 10 }, (_, i) => [`T${i}`, 20 - i]);
  const tints = deliveredTiles(view([...themes, ["", 1]]), FR_TONGUE).map((t) => t.tint);
  assert.deepEqual(tints, ["red", "orange", "yellow", "green", "teal", "blue", "violet", "pink", "", "", ""]);
});

test("a board that delivered nothing has no tile", () => {
  assert.deepEqual(deliveredTiles(view([]), FR_TONGUE), []);
});

test("`?shape=` is read: the network by default on a wide screen, the islands on a narrow one, an odd value is the default", () => {
  assert.equal(deliveredShape({}, false), "network");
  assert.equal(deliveredShape({}, true), "islands");
  assert.equal(deliveredShape({ shape: "islands" }, false), "islands");
  assert.equal(deliveredShape({ shape: "network" }, true), "network");
  assert.equal(deliveredShape({ shape: ["islands"] }, false), "islands");
  assert.equal(deliveredShape({ shape: "cube" }, false), "network");
});

test("the shape is written only when it is not the one the screen would give", () => {
  assert.deepEqual(deliveredShapeQuery("network", false), {});
  assert.deepEqual(deliveredShapeQuery("islands", false), { shape: "islands" });
  assert.deepEqual(deliveredShapeQuery("islands", true), {});
  assert.deepEqual(deliveredShapeQuery("network", true), { shape: "network" });
});
