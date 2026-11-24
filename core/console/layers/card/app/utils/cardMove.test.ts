import { test } from "node:test";
import assert from "node:assert/strict";
import { cardMove, cardRouteNumber } from "./cardMove.ts";

const card = (id: string) => ({ name: "cards-id", params: { id } });
const board = { name: "boards-id", params: { id: "abc123" } };
const artifact = (id: string) => ({ name: "cards-id-artifacts-type", params: { id, type: "plan" } });

test("a card's number is read from the card's route alone", () => {
  assert.equal(cardRouteNumber(card("2")), "2");
  assert.equal(cardRouteNumber(board), null);
  assert.equal(cardRouteNumber(artifact("2")), null);
});

test("from a card to another card the page arrives forward", () => {
  assert.equal(cardMove(card("1"), card("2")), "forward");
});

test("from or to anything but a card, or on the same card, nothing moves", () => {
  assert.equal(cardMove(board, card("1")), null);
  assert.equal(cardMove(card("1"), board), null);
  assert.equal(cardMove(artifact("1"), card("2")), null);
  assert.equal(cardMove(card("1"), artifact("2")), null);
  assert.equal(cardMove(card("1"), card("1")), null);
});
