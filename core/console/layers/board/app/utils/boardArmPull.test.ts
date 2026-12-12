import { test } from "node:test";
import assert from "node:assert/strict";
import { boardPullChoosable, boardPullRequest, boardPullTypeChosen, boardPullBirth, boardPullAddressReadable, boardPullStateText, boardPullStateOf, boardPullEntries, boardPullOwedText } from "./boardArmPull.ts";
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
  assert.equal(boardPullBirth(states, { birth: "unknown" }), "unknown");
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

const owes = { decision: "framing", label: "Verdict de cadrage", gate: "build", gate_label: "Implémentation" };
const work = { id: "work", label: "Travail", birth: "framing", births: [{ state: "framing", label: "Cadrage", owes: [] }, { state: "review", label: "Revue", owes: [owes] }] };

test("473:C12 the states offered are its type's births, the first its birth", () => {
  assert.deepEqual(boardPullEntries(work).map((e) => e.state), ["framing", "review"]);
  assert.deepEqual(boardPullEntries(work).map((e) => e.label), ["Cadrage", "Revue"]);
  assert.deepEqual(boardPullEntries({ births: undefined }), []);   // a core that does not say
});

test("473:C12 what a birth still owes is said with its gate", async () => {
  const { tongueOf } = await import("../../../../test/i18n.ts");
  const [framing, review] = boardPullEntries(work);
  assert.equal(boardPullOwedText(framing!, tongueOf("fr")), "");
  assert.equal(boardPullOwedText(review!, tongueOf("fr")), "devra encore : Verdict de cadrage, pour revenir en Implémentation");
  assert.equal(boardPullOwedText(review!, tongueOf("en")), "will still owe: Verdict de cadrage, to go back to Implémentation");
});

test("473:C12 the request carries the state chosen, and none when none is", () => {
  assert.deepEqual(boardPullRequest("p", "#4", "work", "", "review"), { board: "p", pull: "#4", type: "work", brief: "", state: "review" });
  assert.deepEqual(boardPullRequest("p", "#4", "work", ""), { board: "p", pull: "#4", type: "work", brief: "" });
});
