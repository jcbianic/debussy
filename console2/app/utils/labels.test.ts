import assert from "node:assert/strict";
import test from "node:test";
import { L } from "./labels.ts";

test("barre de verdict à « À valider » : Valider / Renvoyer, la note et ses toasts nomment Renvoyer, plus jamais Ajuster ni Go", () => {
  const w = L.card.verdict.words(true);
  assert.equal(w.go, "Valider"); assert.equal(w.adjust, "Renvoyer"); assert.equal(w.adjustIcon, "i-lucide-corner-up-left");
  assert.equal(w.placeholder, "Note pour Renvoyer ou Rejeter"); assert.equal(w.adjusted, "Renvoyé à sa session");
  assert.match(w.hint, /Renvoyer la renvoie à sa session/); assert.match(w.noteIgnored, /Clique Renvoyer/);
  for (const text of Object.values(w)) assert.doesNotMatch(text, /Ajuster|\bGo\b/);
});

test("barre de verdict au cadrage : Go / Ajuster, inchangés", () => {
  const w = L.card.verdict.words(false);
  assert.equal(w.go, "Go"); assert.equal(w.adjust, "Ajuster"); assert.equal(w.adjustIcon, "i-lucide-pencil-line");
  assert.equal(w.placeholder, "Note pour Ajuster ou Rejeter"); assert.equal(w.adjusted, "Cadrage renvoyé à l'ajustement");
  assert.match(w.hint, /^Après le go/); assert.match(w.noteIgnored, /Clique Ajuster/);
});

test("la tuile : « Ouvrir la carte » remplace « Voir le fil », les cases du pied et le squelette fixe ont leurs mots", () => {
  assert.equal(L.tile.openCard, "Ouvrir la carte");
  assert.equal(L.tile.answerCta, "Répondre"); assert.equal(L.tile.decideCta, "Trancher");
  assert.equal(L.tile.totalTime, "Temps total cumulé"); assert.equal(L.tile.totalCost, "Coût cumulé");
  assert.equal(L.tile.orchestrated, "Orchestrée"); // la fiche (card/Head.vue) la garde
});

test("les textes du board de production ne nomment aucun contexte", () => {
  assert.equal(L.boards.productionAll, "tous les contextes de production");
  assert.doesNotMatch(L.boards.productionAll, /\bData\b|\bTempo\b/);
  assert.doesNotMatch(L.boards.productionSoon, /\bData\b|\bTempo\b/);
});
