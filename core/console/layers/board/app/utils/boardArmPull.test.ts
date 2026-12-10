import { test } from "node:test";
import assert from "node:assert/strict";
import { boardPullChoosable, boardPullRequest, boardPullTypeChosen, boardPullBirth, boardPullAddressReadable, boardPullStateText, boardPullStateOf } from "./boardArmPull.ts";
import type { BoardPull } from "./boardArmPull.ts";

const pull = (number: number, more: Partial<BoardPull> = {}): BoardPull =>
  ({ number, ref: `acme/app#${number}`, title: "t", url: "", body: "", author: "lea", state: "open", draft: false, head: "h", base: "main", card: null, refusal: "", why: "", last_type: "", ...more });
const types = [{ id: "std", label: "Standard", birth: "framing" }, { id: "resume", label: "Reprise", birth: "review" }];
const states = [{ id: "framing", label: "Cadrage" }, { id: "review", label: "Revue" }];

test("442:C9 a pull request is armed from what the person typed, with the type chosen and the brief added", () => {
  assert.deepEqual(boardPullRequest("p", " #418 ", "resume", "Reste le HTTP."), { board: "p", pull: "#418", type: "resume", brief: "Reste le HTTP." });
});

test("442:C9 a row is chosen unless GitHub or the registry refuse it: armed, held and fork rows are not", () => {
  assert.equal(boardPullChoosable(pull(1)), true);
  assert.equal(boardPullChoosable(pull(2, { draft: true })), true);   // a draft is armed
  for (const refusal of ["ARMED", "HELD", "FORK"]) assert.equal(boardPullChoosable(pull(3, { refusal, card: 9 })), false, refusal);
});

test("442:C9 the type offered first is the last one armed from a pull request, else the board's first; each says where its card is born", () => {
  assert.equal(boardPullTypeChosen(types, "resume"), "resume");
  assert.equal(boardPullTypeChosen(types, ""), "std");
  assert.equal(boardPullTypeChosen(types, "gone"), "std");   // a type the board no longer has
  assert.equal(boardPullTypeChosen([], "resume"), "");
  assert.equal(boardPullBirth(states, types[1]!), "Revue");
  assert.equal(boardPullBirth(states, { id: "x", label: "X", birth: "unknown" }), "unknown");
});

test("442:C9 an address is read once it holds something", () => {
  assert.equal(boardPullAddressReadable("  "), false);
  assert.equal(boardPullAddressReadable("#418"), true);
});

test("442:C9 a pull request says its state in words, a draft being an open one that says so", async () => {
  const { tongueOf } = await import("../../../../test/i18n.ts");
  const fr = tongueOf("fr");
  assert.deepEqual([pull(1), pull(2, { draft: true }), pull(3, { state: "merged" }), pull(4, { state: "closed" })].map((p) => boardPullStateText(p, fr)), ["ouverte", "brouillon", "fusionnée", "fermée"]);
  assert.equal(boardPullStateOf(pull(2, { draft: true })), "draft");
});
