import { test } from "node:test";
import assert from "node:assert/strict";
import { batchMode, pendingAnswers, sendLabel } from "./answerDraft.ts";

test("batchMode : seulement sur une carte orchestrée avec au moins deux questions ouvertes", () => {
  assert.equal(batchMode(true, 2), true);
  assert.equal(batchMode(true, 1), false);
  assert.equal(batchMode(false, 3), false);
  assert.equal(batchMode(true, 0), false);
});

test("pendingAnswers : seulement les brouillons de questions encore ouvertes, dans l'ordre des questions", () => {
  const draft = { q3: { optionId: "b" }, q1: { text: "  oui, vas-y  " }, q9: { optionId: "x" } };
  assert.deepEqual(pendingAnswers(draft, ["q1", "q2", "q3"]), [
    { question: "q1", text: "oui, vas-y" },
    { question: "q3", optionId: "b" },
  ]);
});

test("pendingAnswers : un texte vide ou blanc sans option n'est pas une réponse", () => {
  const draft = { q1: { text: "   " }, q2: { text: "" }, q3: { optionId: "a", text: " " }, q4: {} };
  assert.deepEqual(pendingAnswers(draft, ["q1", "q2", "q3", "q4"]), [{ question: "q3", optionId: "a" }]);
});

test("pendingAnswers : option et texte ensemble sont gardés", () => {
  assert.deepEqual(pendingAnswers({ q1: { optionId: "a", text: " précision " } }, ["q1"]), [{ question: "q1", optionId: "a", text: "précision" }]);
});

test("sendLabel : singulier pour 1, pluriel dès 2", () => {
  assert.equal(sendLabel(1), "Envoyer la réponse");
  assert.equal(sendLabel(2), "Envoyer les 2 réponses");
  assert.equal(sendLabel(3), "Envoyer les 3 réponses");
});
