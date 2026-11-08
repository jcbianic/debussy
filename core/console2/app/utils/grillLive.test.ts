import assert from "node:assert/strict";
import test from "node:test";
import { canAgree, grillCommand, messageCommand, needsNote, nextOpen, talkLines } from "./grillLive.ts";
import { LATER } from "./releases.ts";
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

test("un message libre est un grill-message rogné que le contrat accepte ; vide ou trop long est refusé", () => {
  const say2 = { empty: "vide", tooLong: "long" };
  const b = messageCommand("1.6.0", "  Quel coût ?  ", say2);
  assert.ok(b.ok);
  assert.deepEqual(b.command, { kind: "grill-message", id: "1.6.0", text: "Quel coût ?" });
  assert.deepEqual(parseReleaseCommand(b.command), b.command);
  assert.deepEqual(messageCommand("1.6.0", "  ", say2), { ok: false, error: "vide" });
  assert.deepEqual(messageCommand("1.6.0", "x".repeat(4001), say2), { ok: false, error: "long" });
  assert.throws(() => parseReleaseCommand({ kind: "grill-message", id: "1.6.0", text: "x", extra: 1 }));
  assert.throws(() => parseReleaseCommand({ kind: "grill-message", id: "1.6.0", text: " " }));
});

test("le fil libre se lit : Toi pour le Directeur, le département sinon", () => {
  const l = talkLines([{ from: "director", at: "1", text: "a", me: true }, { from: "product", at: "2", text: "b", me: false }, { from: "", at: "3", text: "c", me: false }], "Toi", "Product");
  assert.deepEqual(l.map((x) => [x.by, x.me]), [["Toi", true], ["product", false], ["Product", false]]);
  assert.deepEqual(talkLines(undefined, "Toi", "Product"), []);
});

test("après une réponse, la question ouverte suivante : après l'indice, sinon la première ; toutes tranchées, l'indice tel quel", () => {
  const g = (...answers: (string | null)[]) => answers.map((answer) => ({ answer }));
  assert.equal(nextOpen(g("A", null, "B", null), 0), 1);
  assert.equal(nextOpen(g("A", "B", null, LATER), 1), 2);
  assert.equal(nextOpen(g("A", "B", "C", LATER), 2), 3);   // « Plus tard » n'est pas tranché
  assert.equal(nextOpen(g(null, "A", null, "B"), 2), 0);   // rien après : retour au début
  assert.equal(nextOpen(g("A", null, "B"), 1), 1);   // la seule ouverte est celle-ci (relue avant que le cœur l'ait tranchée)
  assert.equal(nextOpen(g("A", "B", "C"), 1), 1);
  assert.equal(nextOpen([], 0), 0);
});
