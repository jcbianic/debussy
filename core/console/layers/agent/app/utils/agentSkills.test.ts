import { test } from "node:test";
import assert from "node:assert/strict";
import { installable, skillProblem, skillUse, sourceLine, toSourceRequest, type LibrarySkill } from "./agentSkills.ts";

test("a skill's use says never used, or its calls and the day of the last one", () => {
  assert.equal(skillUse({ calls: 0, never_used: true, last_used: "" }, "UTC"), "jamais utilisé");
  assert.equal(skillUse({ calls: 1, never_used: false, last_used: "2026-11-16T21:00:00Z" }, "UTC"), "1 appel · dernier 2026-11-16");
  assert.equal(skillUse({ calls: 1, never_used: false, last_used: "2026-11-16T23:30:00Z" }, "Europe/Paris"), "1 appel · dernier 2026-11-17");
  assert.equal(skillUse({ calls: 3, never_used: false, last_used: "" }, "UTC"), "3 appels · dernier —");
});

test("an installed skill no library holds is a problem; the others are not", () => {
  assert.match(skillProblem({ installed: true, in_catalogue: false }), /aucune bibliothèque/);
  assert.equal(skillProblem({ installed: true, in_catalogue: true }), "");
  assert.equal(skillProblem({ installed: false, in_catalogue: false }), "");   // called without being installed: nothing to fix
});

test("only the skills not installed yet may be installed, and a source is trimmed and said in a line", () => {
  const skills = [{ name: "a", installed: true }, { name: "b", installed: false }] as LibrarySkill[];
  assert.deepEqual(installable(skills).map((s) => s.name), ["b"]);
  assert.equal(toSourceRequest("  acme/skills \n"), "acme/skills");
  assert.equal(sourceLine({ source: "acme/skills", kind: "remote", skills: 2 }), "acme/skills · dépôt Git · 2 skills");
  assert.equal(sourceLine({ source: "/lib", kind: "path", skills: 1 }), "/lib · dossier · 1 skill");
});
