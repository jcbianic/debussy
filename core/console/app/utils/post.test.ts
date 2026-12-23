import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../test/i18n.ts";
import { postSaid } from "./post.ts";

const said = (of: string, post = "") => [postSaid({ function: of, post }, tongueOf("fr")), postSaid({ function: of, post }, tongueOf("en"))];

test("a post is a sentence of the reader's language: a type's handler takes its cards, a state's steward keeps it", () => {
  assert.deepEqual(said("handler", "work"), ["Prend les cartes « work »", "Handles “work” cards"]);
  assert.deepEqual(said("stage-steward", "Atterrissage"), ["Garde l'état « Atterrissage »", "Keeps the “Atterrissage” state"]);
});

test("a steward of a whole reads by its title; a function the console does not know by its label, else its word", () => {
  assert.deepEqual(said("board-steward"), ["Board Steward", "Board Steward"]);
  assert.deepEqual(said("instance-steward"), ["Instance Steward", "Instance Steward"]);
  assert.deepEqual(said("keeper", "Archives"), ["Archives", "Archives"]);
  assert.deepEqual(said("keeper"), ["keeper", "keeper"]);
});
