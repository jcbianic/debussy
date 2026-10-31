import assert from "node:assert/strict";
import test from "node:test";
import { canAgree, grillCommand, needsNote } from "./grillLive.ts";
import { parseReleaseCommand } from "../../contract-guildery/releases.ts";

const q = { id: "q1", options: [{ key: "A", label: "Oui", effect: "" }] };
const say = { noteRequired: "note requise", noteTooLong: "trop long" };

test("une option, agree, no, dig, later deviennent un grill-answer que le contrat accepte", () => {
  for (const key of ["A", "agree", "no", "dig", "later"]) {
    const b = grillCommand("1.6.0", q, key, "  ", say);
    assert.ok(b.ok);
    assert.deepEqual(b.command, { kind: "grill-answer", id: "1.6.0", question: "q1", key });
    assert.deepEqual(parseReleaseCommand(b.command), b.command);
  }
});

test("la note est rognée et jointe ; « Autrement » sans note est refusé", () => {
  const b = grillCommand("1.6.0", q, "no", " parce que ", say);
  assert.ok(b.ok && b.command.kind === "grill-answer" && b.command.note === "parce que");
  assert.ok(needsNote("other") && !needsNote("no"));
  assert.deepEqual(grillCommand("1.6.0", q, "other", " ", say), { ok: false, error: "note requise" });
  assert.deepEqual(grillCommand("1.6.0", q, "dig", "x".repeat(3001), say), { ok: false, error: "trop long" });
});

test("« Montre-moi » est un grill-visual, jamais une réponse, et la note est facultative", () => {
  const b = grillCommand("1.6.0", q, "visual", "", say);
  assert.ok(b.ok);
  assert.deepEqual(b.command, { kind: "grill-visual", id: "1.6.0", question: "q1" });
  assert.deepEqual(parseReleaseCommand(b.command), b.command);
});

test("« D'accord » n'existe que sans option et avec une recommandation", () => {
  assert.equal(canAgree({ options: [], rec: { label: "x", by: "p", why: "w" } }), true);
  assert.equal(canAgree({ options: [], rec: undefined }), false);
  assert.equal(canAgree({ options: q.options, rec: { label: "x", by: "p", why: "w" } }), false);
});
