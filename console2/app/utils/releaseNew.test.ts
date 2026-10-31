import assert from "node:assert/strict";
import { test } from "node:test";
import { newReleaseCommand, parseIssues } from "./releaseNew.ts";

const base = { nature: "mineure" as const, word: "accueil", text: "Refondre l'accueil", issues: "", note: "" };

test("le formulaire devient la commande de la v1 : nom <nature>-<mot>, champs facultatifs absents quand vides", () => {
  assert.deepEqual(newReleaseCommand(base), { command: { kind: "release-new", version: "mineure-accueil", text: "Refondre l'accueil" } });
  assert.deepEqual(newReleaseCommand({ ...base, word: " Plan-2 ", issues: "12, 7 #9 7", note: " pour commencer " }),
    { command: { kind: "release-new", version: "mineure-plan-2", text: "Refondre l'accueil", issues: [12, 7, 9], note: "pour commencer" } });
  assert.ok("command" in newReleaseCommand({ ...base, text: "" }));   // sans direction, la v1 demande de l'aide à Product
});

test("chaque champ faux est nommé, sans commande", () => {
  assert.deepEqual(newReleaseCommand({ ...base, word: "a" }), { field: "word" });
  assert.deepEqual(newReleaseCommand({ ...base, word: "-ab" }), { field: "word" });
  assert.deepEqual(newReleaseCommand({ ...base, word: "x".repeat(25) }), { field: "word" });
  assert.deepEqual(newReleaseCommand({ ...base, text: "x".repeat(201) }), { field: "text" });
  assert.deepEqual(newReleaseCommand({ ...base, text: "a\nb" }), { field: "text" });
  assert.deepEqual(newReleaseCommand({ ...base, issues: "abc" }), { field: "issues" });
  assert.deepEqual(newReleaseCommand({ ...base, issues: "1,2,3,4,5,6,7,8,9,10,11,12,13" }), { field: "issues" });
  assert.deepEqual(newReleaseCommand({ ...base, note: "x".repeat(3001) }), { field: "note" });
});

test("parseIssues", () => {
  assert.deepEqual(parseIssues(""), []);
  assert.equal(parseIssues("0"), null);
  assert.equal(parseIssues("3.5"), null);
});
