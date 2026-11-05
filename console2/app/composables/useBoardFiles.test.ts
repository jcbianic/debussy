import assert from "node:assert/strict";
import test from "node:test";
import { firstOf, formatBadge, sizeLabel } from "./useBoardFiles.ts";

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
