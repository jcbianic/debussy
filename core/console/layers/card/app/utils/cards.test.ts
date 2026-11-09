import { test } from "node:test";
import assert from "node:assert/strict";
import { cardEntryText, cardFilterQuery, cardHome, cardMoveText, cardOutcomeText, cardPath, cardRetypeText, cardTypePath } from "./cards.ts";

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
  assert.equal(cardEntryText({ id: 5, at: "", actor: "director", kind: "type", text: "analyse" }), "a donné à la carte le type analyse");
  assert.equal(cardEntryText({ id: 4, at: "", actor: "director", kind: "archived", text: "en double" }), "a archivé la carte : en double");
});

test("a move on the card's board reads as its label, with the board's reason when it is refused", () => {
  assert.equal(cardMoveText({ state: "doing", label: "En cours", refused: "" }), "En cours");
  assert.equal(cardMoveText({ state: "done", label: "Fait", refused: "pas depuis todo" }), "Fait — pas depuis todo");
});

test("a type the board refuses says why, and where a card stands is said in words", () => {
  assert.equal(cardRetypeText({ type: "vite", label: "Vite", refused: "" }), "Vite");
  assert.equal(cardRetypeText({ type: "vite", label: "Vite", refused: "pas par doing" }), "Vite — pas par doing");
  assert.deepEqual((["success", "failure", ""] as const).map(cardOutcomeText), ["finie, réussie", "finie, échouée", "en cours"]);
});

test("a type's cards are reached by its board and its id; without both, all the cards", () => {
  assert.equal(cardTypePath({ board: "le flux", type: "rapide" }), "/cards?board=le%20flux&type=rapide");
  assert.equal(cardTypePath({ board: "flux", type: "" }), "/cards");
  assert.deepEqual(cardFilterQuery({ board: "flux", type: "rapide" }), { board: "flux", type: "rapide" });
  assert.deepEqual(cardFilterQuery({ board: "", type: "rapide" }), {});
});
