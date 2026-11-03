// La surcouche optimiste de la fiche : pure, sans mutation, sans effet quand le geste ne s'applique pas.
import assert from "node:assert/strict";
import test from "node:test";
import type { CardDetailView } from "@contract";
import { withAnswer, withClarification, withPiste } from "./cardOptimistic.ts";

const NOW = "2026-11-03T10:00:00.000Z";
const view = {
  task: "T", rev: "1",
  questions: [
    { id: "q1", text: "?", options: [{ id: "a", label: "A" }], recommendation: { optionId: "a", why: "" }, status: "open", asAtVersion: 1 },
    { id: "q2", text: "?", options: [], recommendation: { optionId: "", why: "" }, status: "answered", answer: { text: "déjà", at: NOW }, asAtVersion: 1 },
  ],
  pistes: { question: "?", asAtVersion: 1, pistes: [{ id: "p1", title: "", summary: "", pros: [], cons: [] }] },
} as unknown as CardDetailView;

test("la réponse passe la question à « répondue » sans muter la vue", () => {
  const next = withAnswer(view, "q1", { optionId: "a", text: " ok " }, NOW);
  assert.equal(next.questions![0]!.status, "answered");
  assert.deepEqual(next.questions![0]!.answer, { optionId: "a", text: "ok", at: NOW });
  assert.equal(view.questions![0]!.status, "open");
  assert.equal(next.questions![1], view.questions![1], "les autres questions gardent leur identité");
});

test("une question déjà répondue, inconnue ou une réponse vide : la même vue", () => {
  assert.equal(withAnswer(view, "q2", { text: "x" }, NOW), view);
  assert.equal(withAnswer(view, "zz", { text: "x" }, NOW), view);
  assert.equal(withAnswer(view, "q1", { text: "  " }, NOW), view);
});

test("la demande de précision ajoute un tour humain, la question reste ouverte", () => {
  const next = withClarification(view, "q1", " Pourquoi ? ", NOW);
  assert.equal(next.questions![0]!.status, "open");
  assert.deepEqual(next.questions![0]!.turns, [{ from: "humain", text: "Pourquoi ?", at: NOW }]);
  assert.equal(withClarification(view, "q1", "", NOW), view);
});

test("la piste est marquée choisie ; une piste inconnue ou déjà choisie : la même vue", () => {
  const next = withPiste(view, "p1");
  assert.equal(next.pistes!.chosen, "p1");
  assert.equal(withPiste(view, "nope"), view);
  assert.equal(withPiste(next, "p1"), next);
});

import { withProofComment, withProofReview } from "./cardOptimistic.ts";
const withProof = { ...view, visual: { keys: [{ id: "k", name: "", expected: "", commit: "c", capturedAt: NOW, devices: [], langs: [], themes: [], variants: [], comments: [] }] } } as unknown as CardDetailView;

test("la revue d'une capture est posée tout de suite ; une clé inconnue : la même vue", () => {
  const next = withProofReview(withProof, "k", "retry", NOW, " flou ");
  assert.deepEqual(next.visual!.keys[0]!.review, { state: "retry", at: NOW, note: "flou" });
  assert.equal(withProof.visual!.keys[0]!.review, undefined);
  assert.equal(withProofReview(withProof, "x", "ok", NOW), withProof);
});

test("le retour sur une capture apparaît envoyé, ancré ou non ; vide : la même vue", () => {
  const next = withProofComment(withProof, "k", { device: "mobile", lang: "fr", theme: "dark", x: 10, y: 20, text: " trop petit " }, "pending:1", NOW);
  assert.deepEqual(next.visual!.keys[0]!.comments, [{ id: "pending:1", device: "mobile", lang: "fr", theme: "dark", x: 10, y: 20, text: "trop petit", at: NOW, status: "sent" }]);
  assert.equal(withProofComment(withProof, "k", { device: "mobile", lang: "fr", theme: "dark", text: " " }, "pending:2", NOW), withProof);
  assert.equal("x" in withProofComment(withProof, "k", { device: "mobile", lang: "fr", theme: "dark", text: "a" }, "pending:3", NOW).visual!.keys[0]!.comments[0]!, false);
});

import { withThreadMessage } from "./cardOptimistic.ts";
test("le message part dans le fil de la carte tout de suite, non lu ; vide : la même vue", () => {
  const next = withThreadMessage(view, " Salut ", "pending:1", NOW);
  assert.deepEqual(next.thread, [{ id: "pending:1", at: NOW, from: "humain", kind: "message", text: "Salut" }]);
  assert.equal(view.thread, undefined);
  assert.equal(withThreadMessage(view, " ", "pending:2", NOW), view);
});
