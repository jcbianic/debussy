import { test } from "node:test";
import assert from "node:assert/strict";
import { laggingOf, versionsOf } from "./versions.ts";

const sha = "0123456789abcdef";

test("une version absente n'a pas de ligne ; les empreintes sont raccourcies à 7 caractères", () => {
  assert.deepEqual(versionsOf({ core: { running: sha, latest: "fedcba9876543210", behind: true } }, "Mauricio"), [
    { key: "core", name: "Moteur", running: "0123456", latest: "fedcba9", behind: true },
  ]);
});
test("l'instance porte le nom de la marque ; sans nom, juste « Instance »", () => {
  const v = { instance: { running: sha, behind: false as const } };
  assert.equal(versionsOf(v, "Mauricio")[0]!.name, "Instance Mauricio");
  assert.equal(versionsOf(v, undefined)[0]!.name, "Instance");
  assert.equal(versionsOf(v, undefined)[0]!.latest, "");
});
test("sans snapshot, aucune ligne", () => {
  assert.deepEqual(versionsOf(undefined, undefined), []);
});
test("seuls les composants dont on sait qu'ils sont en retard comptent : « unknown » n'en est pas un", () => {
  assert.deepEqual(laggingOf({ core: { running: sha, behind: true }, console: { running: sha, behind: "unknown" }, instance: { running: sha, behind: false } }), ["core"]);
  assert.deepEqual(laggingOf(undefined), []);
});
