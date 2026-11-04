import { test } from "node:test";
import assert from "node:assert/strict";
import { boardOf, nextDecision, type QCard } from "./nextDecision.ts";

const c = (task: string, step = "awaiting-verdict", blocked = false): QCard => ({ task, step: step as QCard["step"], ...(blocked ? { blocked: { kind: "framing", reason: "x", at: "" } } : {}) });

test("nextDecision : la suivante dans l'ordre de la colonne", () => {
  assert.equal(nextDecision([c("a"), c("b"), c("c")], "a", "awaiting-verdict")?.task, "b");
  assert.equal(nextDecision([c("a"), c("b"), c("c")], "b", "awaiting-verdict")?.task, "c");
});

test("nextDecision : après la dernière, on reprend en haut de la colonne", () => {
  assert.equal(nextDecision([c("a"), c("b"), c("c")], "c", "awaiting-verdict")?.task, "a");
});

test("nextDecision : la carte décidée n'est jamais rouverte, même encore marquée en attente dans le snapshot", () => {
  assert.equal(nextDecision([c("a")], "a", "awaiting-verdict"), undefined);
  assert.equal(nextDecision([c("a"), c("a")], "a", "awaiting-verdict"), undefined);
});

test("nextDecision : une carte qui a quitté l'étape ou qui est bloquée est sautée", () => {
  assert.equal(nextDecision([c("a"), c("b", "building"), c("c", "awaiting-verdict", true), c("d")], "a", "awaiting-verdict")?.task, "d");
});

test("nextDecision : le même verdict seulement (Valider après Valider, Go après Go)", () => {
  assert.equal(nextDecision([c("a", "validation"), c("b", "awaiting-verdict"), c("c", "validation")], "a", "validation")?.task, "c");
  assert.equal(nextDecision([c("a"), c("b", "validation")], "a", "awaiting-verdict"), undefined);
});

test("nextDecision : colonne vide ou carte décidée absente de la colonne", () => {
  assert.equal(nextDecision([], "a", "awaiting-verdict"), undefined);
  assert.equal(nextDecision([c("b"), c("c")], "a", "awaiting-verdict")?.task, "b");
});

test("boardOf : self pour l'auto-amélioration, production pour les autres contextes", () => {
  assert.equal(boardOf({ context: "self" }), "self");
  assert.equal(boardOf({ context: "tempo" }), "production");
});
