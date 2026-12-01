import { test } from "node:test";
import assert from "node:assert/strict";
import { aboutMessage, markStateChips, stateOfChip } from "./boardTalkAbout.ts";
import { tongueOf } from "../../../../test/i18n.ts";

test("a message about a state says which one, in the language of the page, ahead of what is typed; about none, it is untouched", () => {
  assert.equal(aboutMessage("Qui y travaille ?", { id: "review", label: "Revue" }, tongueOf("fr")), "À propos de l'état « Revue » (review) : Qui y travaille ?");
  assert.equal(aboutMessage("Who works here?", { id: "review", label: "Revue" }, tongueOf("en")), "About the state “Revue” (review): Who works here?");
  assert.equal(aboutMessage("Où en est-on ?", null, tongueOf("fr")), "Où en est-on ?");
});

test("a state the steward names in code is a chip to click: only the ids of the board's states are marked, once", () => {
  const root = document.createElement("div");
  root.innerHTML = "<p>Pour entrer en <code>review</code>, il faut <code>pr</code> et <code>npm test</code>.</p>";
  markStateChips(root, ["review", "plan"]);
  markStateChips(root, ["review", "plan"]);
  const chips = [...root.querySelectorAll("[data-state-chip]")];
  assert.deepEqual(chips.map((c) => c.textContent), ["review"]);
  assert.equal(chips[0]!.getAttribute("role"), "button");
  assert.equal(stateOfChip(chips[0]!), "review");
  assert.equal(stateOfChip(root.querySelectorAll("code")[1]!), null);
});
