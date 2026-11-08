import { test } from "node:test";
import assert from "node:assert/strict";
import { connectionState, fmtAge } from "./connection.ts";

const base = { hasSnapshot: true, status: "live" as const, error: null, lastAt: 1_000_000, now: 1_000_000 };

test("sans snapshot ni erreur : chargement", () => {
  assert.deepEqual(connectionState({ ...base, hasSnapshot: false, status: "idle", lastAt: null }), { state: "loading", ageSec: null });
});
test("sans snapshot avec erreur : erreur, jamais un board vide (même si le flux se reconnecte)", () => {
  assert.equal(connectionState({ ...base, hasSnapshot: false, status: "reconnecting", error: "502", lastAt: null }).state, "error");
});
test("snapshot et flux vivant : live, avec l'ancienneté", () => {
  assert.deepEqual(connectionState({ ...base, now: base.lastAt + 12_400 }), { state: "live", ageSec: 12 });
});
test("avant l'ouverture du flux (idle) avec des données : live", () => {
  assert.equal(connectionState({ ...base, status: "idle" }).state, "live");
});
test("flux coupé après des données : stale (liaison), ancienneté en secondes", () => {
  assert.deepEqual(connectionState({ ...base, status: "reconnecting", now: base.lastAt + 45_000 }), { state: "stale", ageSec: 45, reason: "link" });
});
test("flux reçu mais refusé (contrat inconnu) : stale (données) avec l'erreur gardée", () => {
  const c = connectionState({ ...base, error: "version de contrat inconnue : 2", now: base.lastAt + 3_000 });
  assert.deepEqual(c, { state: "stale", ageSec: 3, reason: "data" });
});
test("la liaison coupée prime sur l'erreur de données", () => {
  assert.equal(connectionState({ ...base, status: "reconnecting", error: "x" }).reason, "link");
});
test("bornes : ancienneté jamais négative (horloges décalées), arrondie, nulle sans date", () => {
  assert.equal(connectionState({ ...base, now: base.lastAt - 5_000 }).ageSec, 0);
  assert.equal(connectionState({ ...base, now: base.lastAt + 499 }).ageSec, 0);
  assert.equal(connectionState({ ...base, now: base.lastAt + 500 }).ageSec, 1);
  assert.equal(connectionState({ ...base, lastAt: null }).ageSec, null);
});
test("fmtAge : secondes, minutes, heures", () => {
  assert.equal(fmtAge(59), "59 s");
  assert.equal(fmtAge(60), "1 min");
  assert.equal(fmtAge(3599), "59 min");
  assert.equal(fmtAge(3600), "1 h");
});
