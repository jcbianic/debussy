import { test } from "node:test";
import assert from "node:assert/strict";
import { cardEntryText, cardHome, cardPath } from "./cards.ts";

test("a card is seen in its board, and among the cards when it has none", () => {
  assert.equal(cardPath({ id: 3, board: "le flux" }), "/boards/le%20flux/cards/3");
  assert.equal(cardHome({ board: "le flux" }), "/boards/le%20flux");
  assert.equal(cardPath({ id: 4, board: "" }), "/cards/4");
  assert.equal(cardHome({ board: "" }), "/cards");
});

test("a journal line says what happened", () => {
  assert.equal(cardEntryText({ id: 1, at: "", actor: "director", kind: "created", text: "Le tableau" }), "a créé la carte « Le tableau »");
  assert.equal(cardEntryText({ id: 2, at: "", actor: "director", kind: "state", text: "en-revue" }), "a passé l'état à en-revue");
});
