import { test } from "node:test";
import assert from "node:assert/strict";
import { cardArtifactIsImage, cardArtifactUrl, cardCanChoose, cardEntryText, cardHome, cardMoveText, cardPath } from "./cards.ts";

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
  assert.equal(cardEntryText({ id: 5, at: "", actor: "id-1", kind: "artifact", text: "demo.gif" }), "a déposé « demo.gif »");
  assert.equal(cardEntryText({ id: 6, at: "", actor: "director", kind: "decision", text: "Validation : Corriger" }), "a décidé : Validation : Corriger");
});

test("an artifact is served by its line, and shown when it is an image", () => {
  assert.equal(cardArtifactUrl(3, 7), "/api/cards/3/artifacts/7");
  assert.equal(cardArtifactIsImage({ name: "capture.PNG" }), true);
  assert.equal(cardArtifactIsImage({ name: "demo.gif" }), true);
  assert.equal(cardArtifactIsImage({ name: "cadrage.md" }), false);
});

test("an option that asks for a note is chosen once it is written", () => {
  assert.equal(cardCanChoose({ id: "go", label: "Go", green: true, note: false }, ""), true);
  assert.equal(cardCanChoose({ id: "fix", label: "Corriger", green: false, note: true }, "  "), false);
  assert.equal(cardCanChoose({ id: "fix", label: "Corriger", green: false, note: true }, "Trop lent."), true);
});

test("a move on the card's board reads as its label, with the board's reason when it is refused", () => {
  assert.equal(cardMoveText({ state: "doing", label: "En cours", refused: "" }), "En cours");
  assert.equal(cardMoveText({ state: "done", label: "Fait", refused: "pas depuis todo" }), "Fait — pas depuis todo");
});
