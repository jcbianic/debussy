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

test("between two cards the page arrives back when the history went back, forward otherwise", () => {
  assert.equal(cardMove(card("2"), card("1"), true), "back");
  assert.equal(cardMove(card("1"), card("2"), false), "forward");
});

test("going back from or to anything but a card moves nothing", () => {
  assert.equal(cardMove(board, card("1"), true), null);
  assert.equal(cardMove(card("1"), board, true), null);
  assert.equal(cardMove(card("1"), card("1"), true), null);
});

test("497 within a suite the page arrives back from a card to one that stands before it, forward after it", () => {
  const suite = [5, 6, 7];
  assert.equal(cardMove(card("6"), card("5"), false, suite), "back");
  assert.equal(cardMove(card("6"), card("7"), false, suite), "forward");
});

test("497 the history that went back wins over the suite", () => {
  assert.equal(cardMove(card("5"), card("6"), true, [5, 6, 7]), "back");
});

test("497 a card out of the suite arrives forward, and a page that is not a card nothing", () => {
  assert.equal(cardMove(card("6"), card("9"), false, [5, 6, 7]), "forward");
  assert.equal(cardMove(card("6"), board, false, [5, 6, 7]), null);
});
