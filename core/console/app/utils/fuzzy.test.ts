import { test } from "node:test";
import assert from "node:assert/strict";
import { distance, fold, matchRank } from "./fuzzy.ts";

test("case and accents are ignored", () => {
  assert.equal(fold("Éléonore"), "eleonore");
  assert.equal(matchRank("Évolution du plan", "evolution"), 0);
  assert.equal(matchRank("evolution", "ÉVOLU"), 0);
});

test("a transposition, a missing, an extra or a wrong letter is forgiven from 4 letters", () => {
  assert.equal(distance("recrues", "rcerues"), 1);
  assert.equal(matchRank("Recrues", "rcerues"), 1);
  assert.equal(matchRank("Recrues", "recues"), 1);
  assert.equal(matchRank("Recrues", "recrrues"), 1);
  assert.equal(matchRank("Recrues", "recroes"), 1);
});

test("two typos are forgiven only from 8 letters", () => {
  assert.equal(matchRank("Schubertiade", "schbuertiade"), 1);
  assert.equal(matchRank("Recrues", "rcerues2"), 1); // 8 letters: transposition and an extra letter
  assert.equal(matchRank("Recrues", "rcerues22"), null);
  assert.equal(matchRank("Recrues", "rcrus"), null); // 5 letters: only one
});

test("a word of 3 letters or less is exact", () => {
  assert.equal(matchRank("Schubert", "sch"), 0);
  assert.equal(matchRank("hr", "hx"), null);
  assert.equal(matchRank("Schubert", "scx"), null);
});
