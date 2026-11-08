import { test } from "node:test";
import assert from "node:assert/strict";
import { canCreateCard, emptyNewCard, cardEntryText, cardMoveText, toCardRequest } from "./cards.ts";

test("a new-card form starts empty, and each call gives a fresh one", () => {
  const a = emptyNewCard();
  assert.deepEqual(a, { title: "", brief: "", board: "", state: "" });
  a.title = "x";
  assert.equal(emptyNewCard().title, "");
});

test("a title is all a card needs", () => {
  assert.equal(canCreateCard(emptyNewCard()), false);
  assert.equal(canCreateCard({ ...emptyNewCard(), title: "   " }), false);
  assert.equal(canCreateCard({ ...emptyNewCard(), title: "Le tableau" }), true);
});

test("the request is the form, trimmed", () => {
  assert.deepEqual(toCardRequest({ title: " T ", brief: " b\n", board: " self ", state: " cadrage " }), { title: "T", brief: "b", board: "self", state: "cadrage" });
});

test("a journal line says what happened", () => {
  assert.equal(cardEntryText({ id: 1, at: "", actor: "director", kind: "created", text: "Le tableau" }), "a créé la carte « Le tableau »");
  assert.equal(cardEntryText({ id: 2, at: "", actor: "director", kind: "state", text: "en-revue" }), "a passé l'état à en-revue");
  assert.equal(cardEntryText({ id: 3, at: "", actor: "director", kind: "archived", text: "" }), "a archivé la carte");
  assert.equal(cardEntryText({ id: 4, at: "", actor: "director", kind: "archived", text: "en double" }), "a archivé la carte : en double");
});

test("a move on the card's board reads as its label, with the board's reason when it is refused", () => {
  assert.equal(cardMoveText({ state: "doing", label: "En cours", refused: "" }), "En cours");
  assert.equal(cardMoveText({ state: "done", label: "Fait", refused: "pas depuis todo" }), "Fait — pas depuis todo");
});
