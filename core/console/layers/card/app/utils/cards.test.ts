import { test } from "node:test";
import assert from "node:assert/strict";
import { cardArtifactIsImage, cardArtifactUrl, cardCanChoose, cardEntryText, cardHome, cardMoveText, cardPath, cardsListQuery, cardsShown, cardsShownQuery } from "./cards.ts";

test("a card is seen in its board, and among the cards when it has none", () => {
  assert.equal(cardPath({ id: 3, board: "le flux" }), "/boards/le%20flux/cards/3");
  assert.equal(cardHome({ board: "le flux" }), "/boards/le%20flux");
  assert.equal(cardPath({ id: 4, board: "" }), "/cards/4");
  assert.equal(cardHome({ board: "" }), "/observability/cards");
});

test("a journal line says what happened", () => {
  assert.equal(cardEntryText({ id: 1, at: "", actor: "director", actor_name: "director", kind: "created", text: "Le tableau", label: "" }), "a créé la carte « Le tableau »");
  assert.equal(cardEntryText({ id: 2, at: "", actor: "director", actor_name: "director", kind: "state", text: "on-hold", label: "" }), "a passé l'état à on-hold");
  assert.equal(cardEntryText({ id: 3, at: "", actor: "director", actor_name: "director", kind: "archived", text: "", label: "" }), "a archivé la carte");
  assert.equal(cardEntryText({ id: 4, at: "", actor: "director", actor_name: "director", kind: "archived", text: "en double", label: "" }), "a archivé la carte : en double");
  assert.equal(cardEntryText({ id: 5, at: "", actor: "director", actor_name: "director", kind: "unarchived", text: "", label: "" }), "a désarchivé la carte");
  assert.equal(cardEntryText({ id: 6, at: "", actor: "director", actor_name: "director", kind: "unarchived", text: "pas en double", label: "" }), "a désarchivé la carte : pas en double");
  assert.equal(cardEntryText({ id: 7, at: "", actor: "id-1", actor_name: "id-1", kind: "artifact", text: "demo.gif", label: "" }), "a déposé « demo.gif »");
  assert.equal(cardEntryText({ id: 8, at: "", actor: "director", actor_name: "director", kind: "decision", text: "Validation : Corriger", label: "" }), "a décidé : Validation : Corriger");
  assert.equal(cardEntryText({ id: 9, at: "", actor: "id-1", actor_name: "card-1", kind: "progress", text: "Plan validé.", label: "" }), "a dit où en est la carte : Plan validé.");
  assert.equal(cardEntryText({ id: 9, at: "", actor: "id-1", actor_name: "id-1", kind: "question", text: "Une page ?", label: "Question au Directeur" }), "Question au Directeur : Une page ?");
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
