import { test } from "node:test";
import assert from "node:assert/strict";
import { cardEntryText, cardHome, cardMoveText, cardPath, cardsListQuery, cardsShown, cardsShownQuery } from "./cards.ts";

test("a card is seen in its board, and among the cards when it has none", () => {
  assert.equal(cardPath({ id: 3, board: "le flux" }), "/boards/le%20flux/cards/3");
  assert.equal(cardHome({ board: "le flux" }), "/boards/le%20flux");
  assert.equal(cardPath({ id: 4, board: "" }), "/cards/4");
  assert.equal(cardHome({ board: "" }), "/cards");
});

test("a journal line says what happened", () => {
  assert.equal(cardEntryText({ id: 1, at: "", actor: "director", kind: "created", text: "Le tableau" }), "a créé la carte « Le tableau »");
  assert.equal(cardEntryText({ id: 2, at: "", actor: "director", kind: "state", text: "en-revue" }), "a passé l'état à en-revue");
  assert.equal(cardEntryText({ id: 3, at: "", actor: "director", kind: "archived", text: "" }), "a archivé la carte");
  assert.equal(cardEntryText({ id: 4, at: "", actor: "director", kind: "archived", text: "en double" }), "a archivé la carte : en double");
  assert.equal(cardEntryText({ id: 5, at: "", actor: "director", kind: "unarchived", text: "" }), "a désarchivé la carte");
  assert.equal(cardEntryText({ id: 6, at: "", actor: "director", kind: "unarchived", text: "pas en double" }), "a désarchivé la carte : pas en double");
});

test("a move on the card's board reads as its label, with the board's reason when it is refused", () => {
  assert.equal(cardMoveText({ state: "doing", label: "En cours", refused: "" }), "En cours");
  assert.equal(cardMoveText({ state: "done", label: "Fait", refused: "pas depuis todo" }), "Fait — pas depuis todo");
});

test("the list shows the cards not archived, or the archived ones alone, as the URL says", () => {
  assert.equal(cardsShown({}), "current");
  assert.equal(cardsShown({ archived: "1" }), "archived");
  assert.equal(cardsShown({ archived: ["true"] }), "archived");
  assert.equal(cardsShown({ archived: "non" }), "current");
  assert.deepEqual(cardsShownQuery("current"), {});
  assert.deepEqual(cardsShownQuery("archived"), { archived: "1" });
  assert.deepEqual(cardsListQuery("current"), { limit: 200 });
  assert.deepEqual(cardsListQuery("archived"), { limit: 200, archived: "true" });
});
