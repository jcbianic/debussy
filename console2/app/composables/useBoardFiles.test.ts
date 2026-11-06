import assert from "node:assert/strict";
import test from "node:test";
import { defaultTab, defaultView, firstOf, flowFrom, formatBadge, sizeLabel } from "./useBoardFiles.ts";

// La liste des fichiers qui définissent le board (lecture seule) : l'étiquette de format et la taille, et le fichier ouvert d'office.
test("le badge de format vient de l'extension : YAML (.yaml et .yml), JSON, MD", () => {
  assert.equal(formatBadge("operating/x.yaml"), "YAML");
  assert.equal(formatBadge("operating/x.yml"), "YAML");
  assert.equal(formatBadge("operating/pipeline.json"), "JSON");
  assert.equal(formatBadge("norms/L5-quality.md"), "MD");
});

test("la taille s'écrit en Ko, ou en octets sous 1 Ko", () => {
  assert.equal(sizeLabel(2048), "2 Ko");
  assert.equal(sizeLabel(512), "512 o");
});

test("le panneau s'ouvre sur le premier fichier de la liste, et sur rien si elle est vide", () => {
  const list = [
    { path: "operating/themes.yaml", label: "Thèmes", format: "yaml" as const, bytes: 10 },
    { path: "operating/pipeline.json", label: "Pipeline", format: "json" as const, bytes: 20 },
  ];
  assert.equal(firstOf(list), "operating/themes.yaml");
  assert.equal(firstOf([]), null);
});

// Le board décrit (étapes) et les fichiers : l'onglet et la vue d'ouverture, et le 404 du flow.
const flow = { kind: "self", mode: "kanban", columns: [], steps: [] };

test("le panneau s'ouvre sur l'onglet Étapes quand un flow existe, sinon sur Fichiers", () => {
  assert.equal(defaultTab(flow, []), "steps");
  assert.equal(defaultTab(flow, [{ path: "operating/themes.yaml" }]), "steps");
  assert.equal(defaultTab(null, [{ path: "operating/themes.yaml" }]), "files");
  assert.equal(defaultTab(null, []), "files");
});

test("les étapes s'ouvrent en kanban", () => {
  assert.equal(defaultView(), "kanban");
});

test("le 404 du flow veut dire rien à montrer, toute autre panne est une erreur", () => {
  assert.equal(flowFrom(404), "empty");
  assert.equal(flowFrom(502), "error");
  assert.equal(flowFrom(400), "error");
  assert.equal(flowFrom(undefined), "error");
});
